"""Build this report chapter and its figures from the finished Fe/Co/Ni sweep."""

import argparse
from collections import Counter
import csv
from html import escape
import json
from pathlib import Path
from statistics import median


PROJECT = Path(__file__).resolve().parents[1]
FAMILIES = {'tetragonal': '四方', 'trigonal': '三方', 'hexagonal': '六方'}
SYSTEMS = ('Fe', 'Co', 'Ni', 'Fe-Co', 'Fe-Ni', 'Co-Ni', 'Fe-Co-Ni')
STOPS = {
    'not_submitted': '无可用模板，未进入采样',
    'generated_spacegroup_mismatch': '生成后空间群与目标群不一致',
    'relaxed_spacegroup_mismatch': '弛豫后空间群与目标群不一致',
    'relaxation_unconverged': '弛豫未收敛',
    'duplicate': '与同批较早保留的结构重复',
    'known_reference': '匹配到已知参考结构',
    'positive_formation_energy': '估计形成能高于 0',
    'candidate': '通过全部筛选',
}
INK, BLUE, GREEN, SLATE = '#243e4b', '#34769a', '#238773', '#a2b1ba'


def read_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def pct(count, total):
    return f'{count / total:.1%}' if total else '—'


def table(headers, rows, label):
    head = ''.join(f'<th scope="col">{escape(str(cell))}</th>' for cell in headers)
    body = '\n'.join('<tr>' + ''.join(f'<td>{escape(str(cell))}</td>' for cell in row) + '</tr>' for row in rows)
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(label)}"><table>'
            f'<thead><tr>{head}</tr></thead><tbody>\n{body}\n</tbody></table></div>')


def figure(file, alt, caption):
    return (f'<figure><img loading="lazy" src="assets/feconi-stage3/{file}" alt="{escape(alt)}">'
            f'<figcaption>{escape(caption)}</figcaption></figure>')


def configure_plots(font):
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import font_manager, pyplot as plt

    if font:
        font_manager.fontManager.addfont(font)
        font_family = font_manager.FontProperties(fname=font).get_name()
    else:
        font_family = 'Microsoft YaHei'
    plt.rcParams.update({'font.family': font_family, 'axes.unicode_minus': False, 'font.size': 12,
                         'axes.labelcolor': INK, 'axes.edgecolor': '#b5c1c8', 'axes.spines.top': False,
                         'axes.spines.right': False, 'axes.titlecolor': INK, 'xtick.color': INK,
                         'ytick.color': INK, 'text.color': INK, 'grid.color': '#e5ebee', 'axes.axisbelow': True})
    return plt


def save(plt, fig, assets, name):
    fig.savefig(assets / name, dpi=150, facecolor='white', bbox_inches='tight', pad_inches=.24)
    plt.close(fig)


def draw_figures(plt, assets, summary, plan, flow, rows, candidates):
    fig, ax = plt.subplots(figsize=(9.2, 4.7), layout='constrained')
    labels, values = zip(*flow, strict=True)
    bars = ax.barh(labels, values, color=[SLATE, BLUE, BLUE, BLUE, BLUE, BLUE, GREEN], height=.58)
    ax.bar_label(bars, labels=[f'{x:,}  |  {pct(x, values[0])}' for x in values], padding=7, color=INK)
    ax.invert_yaxis()
    ax.set(xlim=(0, values[0]*1.28), xlabel='采样槽位或结构数量', title='从 1,400 个计划槽位到 110 条铁磁候选')
    ax.grid(axis='x')
    save(plt, fig, assets, 'screening-flow.png')

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.7), sharex=True, sharey=True, layout='constrained')
    upper_limit = max(100 * entry['candidates'] / entry['slots']
                      for key in ('by_required', 'by_assigned_system') for entry in summary[key].values()) + 5
    for ax, key, caption in zip(axes, ('by_required', 'by_assigned_system'),
                                ('按必含条件', '按传入 WyFormer 的完整体系'), strict=True):
        groups = summary[key]
        y = range(len(SYSTEMS))
        totals = [groups[name]['slots'] for name in SYSTEMS]
        counts = [groups[name]['candidates'] for name in SYSTEMS]
        values = [100*n/total for n, total in zip(counts, totals, strict=True)]
        ax.barh(y, values, color=GREEN if key == 'by_assigned_system' else BLUE, height=.58)
        for pos, value, count, total in zip(y, values, counts, totals, strict=True):
            ax.text(value+.28, pos, f'{count}/{total}', va='center', fontsize=10)
        ax.set(title=caption, yticks=list(y), yticklabels=SYSTEMS, xlim=(0, upper_limit), xlabel='入围数 / 计划槽位（%）')
        ax.grid(axis='x')
    axes[0].invert_yaxis()
    fig.suptitle('元素条件的比较需要区分分组要求和实际化学体系', fontsize=14)
    save(plt, fig, assets, 'by-element-condition.png')

    fig, axes = plt.subplots(3, 1, figsize=(10.7, 7.7), layout='constrained')
    for ax, (family, name) in zip(axes, FAMILIES.items(), strict=True):
        groups = plan['groups'][family]
        data = [summary['by_spacegroup'][str(group)] for group in groups]
        options = (('submitted', '已生成', '#cdd9df'), ('generated_constraints_passed', '生成后符合空间群', BLUE),
                   ('candidates', '最终候选', GREEN))
        for field, label, color in options:
            ax.bar(groups, [item[field] for item in data], width=.9, color=color, label=label)
        ax.set(title=f'{name} · {len(groups)} 个抽样群号', ylim=(0, 14.5), yticks=[0, 7, 14], ylabel='结构数')
        ax.grid(axis='y')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='outside upper center', ncols=3, frameon=False, fontsize=10)
    axes[-1].set_xlabel('空间群编号（未抽样的群号留空）')
    save(plt, fig, assets, 'by-space-group.png')

    fig, ax = plt.subplots(figsize=(8.4, 4.8), layout='constrained')
    for group, label, color in (([row for row in rows if row['p_fm'] and row['status'] != 'candidate'], '已评分未入围', SLATE),
                                (candidates, '最终入围', GREEN)):
        ax.scatter([float(row['p_fm']) for row in group], [float(row['moment_muB_A3']) for row in group],
                   color=color, label=label, alpha=.66, s=25, linewidths=0)
    ax.axvline(plan['fm_cutoff'], color=BLUE, linestyle='--', linewidth=1.2, label='P(FM) 门槛 0.50')
    ax.grid()
    ax.set(xlim=(.22, 1.0), xlabel='模型预测铁磁概率 P(FM)', ylabel='预测单位体积磁矩（μB/Å³）',
           title='557 条有磁性评分的结构')
    ax.legend(loc='upper left', frameon=False, fontsize=10)
    save(plt, fig, assets, 'magnetic-scores.png')

    fig, ax = plt.subplots(figsize=(8.4, 4.5), layout='constrained')
    hull = [1000*float(row['hull_eV_atom']) for row in candidates]
    ax.hist(hull, bins=list(range(0, 51, 5)), color=GREEN, edgecolor='white')
    middle = median(hull)
    ax.axvline(middle, color=INK, linestyle='--', label=f'中位数 {middle:.1f} meV/原子')
    cutoff = 1000*plan['hull_cutoff_eV_atom']
    ax.axvline(cutoff, color=BLUE, linewidth=1.4, label=f'入围上限 {cutoff:.0f} meV/原子')
    ax.set(xlim=(0, 52), xlabel='CHGNet 估计凸包上能量（meV/原子）', ylabel='候选数',
           title='110 条最终候选的估计热力学稳定性')
    ax.grid(axis='y')
    ax.legend(frameon=False, fontsize=10)
    save(plt, fig, assets, 'candidate-hull.png')


def write_chapter(path, summary, plan, flow, rows, candidates):
    counts = summary['total']
    n = counts['candidates']
    family_rows = [(FAMILIES[key], len(plan['groups'][key]), entry['slots'], entry['submitted'],
                    entry['generated_constraints_passed'], entry['unique_relaxed'], entry['candidates'],
                    pct(entry['candidates'], entry['slots'])) for key, entry in summary['by_crystal_family'].items()]
    composition_rows = lambda key: [(
        group, entry['slots'], entry['submitted'], entry['unique_relaxed'], entry['predicted_fm'],
        entry['candidates'], pct(entry['candidates'], entry['slots']))
        for group in SYSTEMS for entry in (summary[key][group],)]
    lookup = {row['id']: row for row in rows}
    cross_group_duplicates = sum(row['status'] == 'duplicate' and row['required'] != lookup[row['duplicate_of']]['required']
                                 for row in rows)
    scored_rows = [row for row in rows if row['p_fm']]
    formed = counts['status']['positive_formation_energy']
    relaxed_mismatch = counts['status']['relaxed_spacegroup_mismatch']
    hull_median = median(1000*float(row['hull_eV_atom']) for row in candidates)
    candidate_groups = len({row['spacegroup'] for row in candidates})
    candidate_formulas = len({row['formula'] for row in candidates})
    ranking = [(row['rank'], row['id'], row['formula'], row['relaxed_spacegroup'], f"{float(row['p_fm']):.4f}",
                f"{float(row['moment_muB_A3']):.4f}", f"{float(row['formation_eV_atom']):.5f}",
                f"{1000*float(row['hull_eV_atom']):.2f}", f"{float(row['score']):.5f}") for row in candidates]
    rank_headers = ('排名', '结构编号', '化学式', '空间群', 'P(FM)', '磁矩（μB/Å³）', '形成能（eV/原子）',
                    '凸包上能量（meV/原子）', '排序分（μB/Å³）')
    first = candidates[0]
    parts = [f'''<h1>Fe、Co、Ni 空间群生成与候选筛选</h1>
<p class="lead">2026 年 12 月 4 日完成。100 个空间群与七种必含元素条件共设置 1,400 个采样槽位，实际生成 1,230 份晶体结构，最终筛出 <strong>{n} 条候选</strong>，占计划槽位的 {pct(n, counts['slots'])}，占已生成结构的 {pct(n, counts['raw_cif'])}。</p>
<nav class="section-nav" aria-label="本页目录"><a data-section="setup">实验设置</a><a data-section="screening">逐级筛选</a><a data-section="conditions">元素与空间群</a><a data-section="scoring">评分与候选排名</a></nav>

<h2 id="setup">实验设置</h2>
<p>在 WyFormer 权重支持的群号中，以固定随机种子 42 抽取四方 56 个、三方 21 个、六方 23 个。七种必含条件共用 100 个群号，每个「群号 × 必含元素」最多尝试两次。允许元素限 Fe、Co、Ni。单元素条件也可包含另外一种或两种元素。例如「必含 Fe+Co」的 200 个槽位中，Fe–Co 与 Fe–Co–Ni 各分配 100 个。完整元素集合固定，WyFormer 通过占位及其重数决定具体配比。</p>
<p>实际分配涉及 550 种「群号 × 完整化学体系」模板池，每池由 WyFormer 尝试解码 32 个模板。通过元素集合、Wyckoff 重数、20 原子上限与接口检查的模板交给固定的 DiffCSP++ 几何适配权重，生成晶格和原子坐标。700 个计划组合中，有 650 个至少生成一份 CIF，598 个至少有一份生成结果通过约束检查。计算流程见<a href="#magnetic-crystal-workflow">整体框架</a>。</p>

<h2 id="screening">逐级筛选及淘汰原因</h2>
<p>生成后核对实际元素、基本几何与目标空间群。随后用 CHGNet 弛豫并再次识别空间群，两次识别都用 0.01 Å 容差。弛豫前只需查 CIF 是否满足指定约束，弛豫后还要检查该结构能否保留指定空间群。对保留结构做全局结构去重，再预测磁性并估计形成能与凸包上能量。</p>''',
    figure('screening-flow.png', '各阶段的数量：' + '、'.join(f'{label} {value:,}' for label, value in flow),
           '每条柱旁的百分比以 1,400 个计划槽位为分母。弛豫空间群保持数包含之后做结构去重的样本。'),
    table(('终止原因或结果', '数量'), [(label, counts['status'][status]) for status, label in STOPS.items()], '筛选终止原因'),
    f'''<p><strong>空间群保持是主要的结构损失。</strong> 1,230 份 CIF 中，192 份在刚生成时已识别为其他空间群。进入弛豫检查的 1,038 条中，{relaxed_mismatch} 条（{pct(relaxed_mismatch, counts['generated_constraints_passed'])}）在弛豫后失去原指定空间群；另有 5 条未收敛。84 条结构在全局去重时被合并，其中 {cross_group_duplicates} 条与另一必含条件下较早保留的结构重复。七种条件的入围数采用保留条目的原提交条件归属。</p>

<h2 id="conditions">哪些元素条件和空间群产生了候选</h2>''',
    figure('by-element-condition.png', '必含 Fe+Co 的入围率最高，实际 Fe–Co 体系为 31/200，Fe–Ni 为 23/200，Fe–Co–Ni 为 56/650',
           '左图按提交的必含条件统计，每组原计划 200 次。右图按送入 WyFormer 的完整元素集合统计，柱上给出候选数与原计划分母。'),
    '<h3>按提交的必含元素条件统计</h3>',
    table(('必含元素', '计划', '生成 CIF', '弛豫后去重并评分', '预测 FM', '最终候选', '候选 / 计划'),
          composition_rows('by_required'), '按必含元素统计'),
    '<h3>按完整化学体系统计</h3>',
    table(('完整体系', '计划', '生成 CIF', '弛豫后去重并评分', '预测 FM', '最终候选', '候选 / 计划'),
          composition_rows('by_assigned_system'), '按完整化学体系统计'),
    '''<p>实际组成中，候选分别来自 Fe–Co（31 条）、Fe–Ni（23 条）和 Fe–Co–Ni（56 条）。三元体系贡献的总数最多，也分配了最多槽位。按原计划槽位比较，Fe–Co 为 15.5%，Fe–Ni 为 11.5%，三元为 8.6%。单元素和 Co–Ni 在本轮抽样与门槛下没有入围；这些结果还受抽样预算和全局去重归属影响。</p>''',
    table(('晶系', '抽取群号数', '计划', '生成 CIF', '生成后符合约束', '弛豫后去重并评分', '最终候选', '候选 / 计划'),
          family_rows, '按晶系统计'),
    figure('by-space-group.png', '三类晶系的各个抽样空间群对应的生成、约束核验与最终候选数量',
           '每个抽样群号原计划 14 个槽位，按群号展示三个阶段。四方 76 号和三方 164 号各有 8 条候选。'),
    f'''<p>四方入围 51 条，主要贡献来自较多的抽样群号；三方入围 31 条，按计划槽位的入围率为 {pct(31, 294)}，高于本轮四方的 {pct(51, 784)} 和六方的 {pct(28, 322)}。最终候选覆盖 {candidate_groups} 个群号、{candidate_formulas} 种约分化学式。每个群号预算只有 14 次，这些差异适合用于定位值得复查的群号。</p>

<h2 id="scoring">评分、稳定性与候选排名</h2>
<p>对去重后保留的 {len(scored_rows)} 条晶体，用冻结的模型 1 v15 从弛豫结构预测 DOS，再用模型 2 v8 读取结构和预测 DOS，得到校准 P(FM) 和体积磁矩。筛选沿用 P(FM) &gt; {plan['fm_cutoff']:.2f}、形成能 ≤ {plan['formation_cutoff_eV_atom']:.0f} eV/原子、凸包上能量 ≤ {plan['hull_cutoff_eV_atom']:.2f} eV/原子，并排除匹配的已知参考结构。形成能与凸包上能量由 CHGNet 和相容竞争相估计。最终按 P(FM) × M 降序排序，M 为非负单位体积磁矩，排序分单位为 μB/Å³。</p>''',
    figure('magnetic-scores.png', '磁性散点图显示大多数已评分结构位于 P(FM)=0.50 右侧，绿色为最终候选',
           '灰点也包含高铁磁概率、因稳定性或已知相筛选而未入围的结构。'),
    f'''<p><strong>磁性分数通过率高，稳定性筛选更严格。</strong> {counts['predicted_fm']} / {len(scored_rows)} 条越过铁磁概率门槛，但最终只有 {n} 条入围。{formed} 条（{pct(formed, len(scored_rows))}）因估计形成能为正被排除。这里的铁磁比例来自模型预测，实际磁序和磁矩要在后续 DFT 中确认。</p>''',
    figure('candidate-hull.png', '入围结构的估计凸包上能量分布，中位数约 16.1 meV/原子，门槛为 50 meV/原子',
           '凸包上能量按现行实现将负的有符号偏移截为 0。接近凸包的候选仍需核验竞争相和 DFT 能量。'),
    f'''<p>入围候选的估计凸包上能量中位数为 {hull_median:.1f} meV/原子。排名第一的是 {escape(first['formula'])}（{escape(first['id'])}），P(FM) 为 {float(first['p_fm']):.4f}，单位体积磁矩为 {float(first['moment_muB_A3']):.4f} μB/Å³，估计凸包上能量为 {1000*float(first['hull_eV_atom']):.2f} meV/原子。下表列出前十条及一份可展开的完整排名。</p>''',
    table(rank_headers, ranking[:10], '前十条候选排名'),
    f'<details><summary>展开全部 {n} 条候选排名</summary>\n{table(rank_headers, ranking, "完整候选排名")}\n</details>',
    '<p class="note">数据来源为本次服务器队列的逐条结果、候选排名、群号计划和汇总。模型分数用于后续验证的排序。</p>']
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n\n'.join(parts) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path, help='Directory containing the completed experiment CSVs and JSON files')
    parser.add_argument('--project', type=Path, default=PROJECT)
    parser.add_argument('--font', type=Path, help='Path to a font with Chinese glyphs')
    args = parser.parse_args()
    rows = read_rows(args.results / 'all_attempts.csv')
    candidates = read_rows(args.results / 'candidates.csv')
    summary = json.loads((args.results / 'summary.json').read_text('utf-8'))
    plan = json.loads((args.results / 'plan.json').read_text('utf-8'))
    counts = summary['total']
    stops = Counter(row['status'] for row in rows)
    eligible = {row['id'] for row in rows if row['status'] == 'candidate'}
    if (dict(stops) != counts['status'] or set(stops) != STOPS.keys() or len(rows) != counts['slots']
            or len(candidates) != len(eligible) or {row['id'] for row in candidates} != eligible
            or [int(row['rank']) for row in candidates] != list(range(1, len(candidates)+1))):
        raise ValueError('Results, candidate list and summary do not describe the same finished sweep')
    relaxed = counts['generated_constraints_passed'] - stops['relaxation_unconverged']
    flow = [('计划槽位', counts['slots']), ('已生成 CIF', counts['raw_cif']),
            ('生成后约束有效', counts['generated_constraints_passed']), ('弛豫收敛', relaxed),
            ('弛豫后保持群号', relaxed - stops['relaxed_spacegroup_mismatch']),
            ('去重后完成评分', counts['scored']), ('最终候选', counts['candidates'])]
    assets = args.project / 'assets/feconi-stage3'
    assets.mkdir(parents=True, exist_ok=True)
    draw_figures(configure_plots(args.font), assets, summary, plan, flow, rows, candidates)
    write_chapter(args.project / 'content/stage3/feconi-results.html', summary, plan, flow, rows, candidates)


if __name__ == '__main__':
    main()
