# 磁体 DOS 实验报告项目

课题组成员可从 [公开报告仓库](https://github.com/wustwyh/magnet-dos-report) 创建分支或 Fork。克隆后在仓库根目录运行 `python scripts/build.py --output dist`，打开 `dist/index.html#collaboration` 阅读、复制或下载 GPT 修改教程。提交 Pull Request 时附上预览结果。拥有仓库写入权限的组员可以在静态报告检查通过后自行合并。

GitHub Actions 会构建提交到 `main` 的版本以及发往 `main` 的 Pull Request。管理员启用自动发布时，在 GitHub 的 `modelscope-production` 环境设置 `MODELSCOPE_API_TOKEN`，并把仓库 Actions 变量 `MODELSCOPE_PUBLISH_ENABLED` 设为 `true`。发布任务使用 `main` 上的已合并版本，每次仅上传构建生成的静态报告。魔搭发布目标为 `wyh666a/dos`。

用户指定的唯一报告目录是 `E:/codes/实验室/ai4s/磁体/汇报/DOS实验报告/`，入口为该目录的 `index.html`。维护源码统一放在本 `项目源码/` 文件夹。构建直接更新上一级报告目录，不再生成另一套 dist 站点，也不在汇报根目录新建报告。支持直接双击和断网浏览。旧的独立报告与根目录入口集中归档到 `汇报/归档_重构前报告/`，不再维护兼容跳转。

## 如何修改和撰写

- `content/chapters.json`：章节顺序、名称和所属主题。
- `content/model1-v789/*.html`：v7、v8、v9 的正文，各节单独编辑；只写正文，不重复写整页导航和样式。
- `content/history/*.html`：迁入的历史报告。为保留历史图表与交互，使用隔离布局展示；原始字体、单位、实验口径仍属于各历史版本。
- `src/app.js`、`src/style.css`：全站导航和公共样式。
- `data/model1-v789.json`、`data/model1-v789-summary.csv`：由真实日志提取的成绩、完整逐轮记录和样例清单。
- `assets/model1-v789/`：训练曲线和同材料 DOS 对比图。
- `scripts/generate_v789.py`：从已保存预测和日志重新生成对比数据、图表和正文；不训练模型，不使用测试集。
- `scripts/build.py`：组装章节、复制资产、检查引用、更新离线报告。按用户要求不生成压缩包。

修改正文后，在本 `项目源码/` 目录执行 `python scripts/build.py`。也可以用 `npm run build`，只需要 Python，不安装 npm 依赖。页面、图表和章节数据均输出到上一级 `DOS实验报告/`。不自动生成压缩包，由用户自行压缩。避免直接编辑发布文件后被构建覆盖。

重新从训练产物生成 v7/v8/v9 章节：在项目目录运行 `E:/codes/实验室/ai4s/磁体/pipeline/.venv-mattergen-cu121/Scripts/python.exe scripts/generate_v789.py`，然后再构建。生成器会重写该章正文，请先把人工修改同步回生成器。

新增章节：在 `content/` 下建正文片段目录，在 `chapters.json` 中增加 `id`、`title`、`group` 和 `sections`，再构建。图片放到 `assets/` 并用 `assets/...` 引用。新内容共用全站样式，无需另建完整 HTML。

首页为整体框架。阶段 1 展示 DOS 与磁性预测，阶段 2 记录 WyFormer + DiffCSP++ 的历史强化学习对照，阶段 3 展示 Fe、Co、Ni 空间群生成结果及 MatterGen 的历史筛选与评分。MatterGen 生成实验和目标 DOS 获取在归档中查阅。新增版本沿用对应章节的 `group`，使用独立的 `id`。

`scripts/generate_feconi_report.py <实验结果目录> --font <中文字体文件>` 从完成队列的两个 CSV、计划和汇总重新生成阶段 3 的 Fe、Co、Ni 章节及五张图，绘图需要 Matplotlib。公开报告只包含分析表与图，逐条 CSV 和 CIF 保存在本机实验输出目录。

重建模型 3 的本机评分章节时，给 `scripts/report_final_models.py` 传入原运行目录，并用 `--local-scoring` 指向含中文 CSV 与汇总的离线评分目录，用 `--screening-results` 指向补算后的稳定性结果 JSON。两个参数一起使用时，构建会更新阶段 2 的模型 3 及阶段 3 的 MatterGen 候选排名。两页共用同一份排名和同一组能量、磁性输入口径。

`scripts/migrate_history.py` 用于首次迁入历史报告；已有源章节不会重复导入。旧的 `pipeline/report_model1_v7_v8.py` 入口已改为调用本项目生成器与构建器，直接执行该入口也不会恢复旧版散落首页。

## 发布与检查

直接打开上一级 `index.html` 阅读完整报告，不需要服务器、联网或外部字体/CDN。页面按需加载章节，历史长报告不影响首次打开速度。用户自行决定是否压缩和分享，构建脚本不打包。

可将 `index.html`、`app.js`、`manifest.js`、`style.css` 及 `assets/`、`chapters/`、`data/` 放到魔搭创空间的 Static 应用根目录。后续更新同一创空间即可保留一个分享地址。发布脚本从上述路径收集站点文件。线上进度及发布状态以本次构建与发布记录为准。

成绩明确区分验证集和测试集；本章全部为验证集。v7/v8 以窗内 DOS MAE 选权重，v9 以铁磁 AP 选权重，比较时必须保留这一差异。发布项目不包含数据库、模型权重或凭据。

验收脚本 `scripts/check_site.py` 使用本机 Edge 无头浏览器与 Python websocket-client 检查全部离线路由、图片、窄屏菜单和横向溢出，并截图；它是开发检查工具，不是读报告或构建时的依赖。检查记录位于 `data/site-check.json`。
