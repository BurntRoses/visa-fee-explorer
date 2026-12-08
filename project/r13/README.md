# R13 研究工作区

[在线研究预览](https://burntroses.github.io/visa-fee-explorer/r13-preview/) · [全面审计报告](全面审计报告.md) · [审计清单](审计清单.csv) · [数据规范与研究方法](数据规范与研究方法.md) · [调查档案](results/各国逐年调查档案.csv) · [SQLite 数据库](results/visa-r13.sqlite) · [离线工作台](../app/签证这笔钱-离线版.html)

在线式静态资源在 `project/app`。用本地静态服务器打开 index.html 或直接打开离线 HTML。公共首页使用 R12，研究预览在独立路径。

在仓库根目录、已安装 project/requirements.txt 及浏览器的环境运行下列命令。本地 R12 分卷在仓库相邻目录 R12归档，R13 新归档文件在本目录 sources。完整工作树中已含所需原件。一键重建入口为 `python project/r13/rebuild.py --r12-project ../R12复现/project`。恢复分卷先验证清单，不覆盖内容不同的文件。

```sh
python project/r13/restore_archives.py ../R12归档
python project/r13/build.py
python project/r13/coverage_release.py
python project/r13/publish_research.py
python project/r13/backtest.py
python project/r13/check_reproduction.py ../R12复现/project
python project/r13/check_analysis.py
python project/scripts/build_app.py --published
python project/r13/check_browser.py
```

复算旧版的副本与研究库分开。用 R12 发布仓库建立副本，解开原件；从冻结的 sources.json 恢复下载登记（restore_registers.py）；先执行 rebuild_all.py 中直到 research_asia_pacific.py 的步骤，使用 restore_historical_inputs.py 重建旧澳洲模型基线和已标注来源的转录输入，再按 rebuild_all.py 的顺序执行全部研究包及两个总账脚本。白皮书依赖单独记录，费用总账可独立构建。原始工作簿的跨期比较使用最新可核版次。完整 R12 数据包的 SHA-256 为 `2e2ff0237d98c05881e174249f611bbe390ba94f252991b660f338a82d04d6a9`。

发布候选尚缺金额与完整性证据。运行结果、产物与发布阻塞以全面审计报告和逐项台账为准。
