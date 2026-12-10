# 无线服务缺席时的启动就绪修复

0.1.1 的 watcher 只有读到 `baiduCarlifeWireless` 的连接状态才写入 `up`。设备的 RSI 服务列表可能暂时只返回有线 CarLife 和其他手机服务，manager 因此在四十秒后退出，BetterMEB 将插件锁存为启动失败。

## 架构决定

就绪表示 watcher 已完成配置和工具校验、触发方式可用，并通过 RSI 订阅读到一条完整的 `/phoneconnectionmanager/services` 数据帧。就绪不再依赖手机当前提供无线 CarLife 服务，也不代表手机已经连接。完整空服务数组是可用数据；订阅确认、错误帧、其他资源数据和截断帧不满足首次就绪条件。RSI 持续不可用时仍保留 manager 的四十秒启动失败和清理流程。

有效快照中没有 `baiduCarlifeWireless` 时，watcher 写入 `state=waiting_service`，记录一次等待提示，清除旧设备候选和触发边沿状态，不发起连接。后续快照出现无线服务后继续原有的状态解析、手机广播检测或 RSI 设备边沿触发、冷却和连接确认流程。就绪后暂时读不到有效快照时记录 `state=unknown` 并继续轮询。

## 修改范围

- `bin/watcher`：验证完整 RSI 服务数据帧，将运行就绪与无线服务存在分离，增加等待状态和日志。
- `bin/manager`：说明 `up` 回执表示 RSI 与触发方式已完成校验。
- `manifest.json`：运行包版本递增至 0.1.2；保留默认关闭自启和原有超时、进程组与清理策略。
- `tests/test_snapshot.py`：覆盖空列表、有线服务、转义 URI、设备名称中的括号、确认消息、错误、错误资源、截断帧及跨帧拼接。
- `tests/test_lifecycle.py`：覆盖等待超过旧启动期限、延迟出现无线服务后的模拟连接、RSI 错误与恢复、RSI 持续错误仍启动失败、单实例及独立清理。

`plugin.json` 和根目录 `catalog.tsv` 继续指向已发布的 0.1.1；0.1.2 为本地候选。现有发布工具允许运行清单版本高于目录版本，正式发布时由 CI 构建并更新真实附件摘要与目录，不手写未发布下载链接。

## 验证结果

本地运行四项快照解析测试通过；五项 Linux 生命周期测试在 macOS 正确跳过。shell 语法检查、`python3 tools/plugin-release.py check-catalog`、`python3 -B tools/test-plugin-release.py`（20 项）、打包和逐文件权限/内容/摘要验证通过。真实设备采集的 RSI 多帧输出通过新解析条件。

在 S2995 Linux 设备的独立临时目录中运行候选 manager/watcher，使用测试专属 `RSI_SUB` 与 `RSI_SEND`，四组场景全部通过：

1. 无无线服务时就绪并等待超过四十秒，不产生连接请求；拒绝第二个实例；随后提供模拟服务与设备，完成模拟连接并正常清理。
2. RSI 返回权限错误时无 ready、无连接请求，通讯恢复后进入等待服务。
3. manager 被 SIGKILL 后，独立 cleanup 可停止 watcher 和 RSI 子进程，重复清理得到 `CLEAN`。
4. RSI 持续错误时仍在启动期限后退出，无 ready，清理为 `CLEAN`。

随后通过 BetterMEB 本地包升级接口将 0.1.1 升级为候选 0.1.2，operation 成功，配置和 data 保留。真实 RSI、`wlap` 与 `tcpdump` 环境下插件进入 `RUNNING`，业务状态为 `waiting_service`，九个插件同时运行。经正常停止确认 `CLEAN` 且子进程记录移除，再次启动成功；实际运行跨越旧版四十秒退出期限。自启仍为关闭。

## 回滚与验证边界

设备持久备份目录 `.carlife-startup-fix-20261210/` 保存旧插件归档、部署前状态、候选包、校验文件及 `rollback.sh`。脚本通过同一升级接口恢复 0.1.1，保留当前配置和 data，`start_after=false` 避免旧版在相同条件下立即再次失败。接口返回 operation ID 后需确认该操作成功。

当前手机尚未提供无线 CarLife 服务，因此没有验证真实手机进入 CarLife、跨重启业务连接或新增固件支持。测试模拟的 `connected` 不作为真实手机连接结论。本次不修改原厂 CarLife、蓝牙、热点或已连接的 CarPlay。
