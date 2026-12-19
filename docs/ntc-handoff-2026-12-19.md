# U30 Air NTC 切换尖峰交接（2026-12-19）

## 当前结论

0040 内核补偿（FGU 有效补偿电阻 31 mΩ）基本消除了充电与停充**稳定状态**的温度差，但切换首秒仍可能出现约 ±1.2 °C 单点尖峰。电池插件已用二次确认抑制尖峰对智能调流的影响；原始 FGU 温度读数仍会跳变，内核根治尚未完成。

## 已完成的实机诊断

1. 构建 `ntc-transition-trace` 分支提交 `7502a9f2e8e87c3c70fce9ac4dc90f7b7a24ce99`：Actions [50309397913](https://github.com/LittleNineTails/airsim-mu300-6.18/actions/runs/50309397913) 成功。裸 Image SHA-256 `33d179677226c4101bae1a299405929a6ba84770299295b5c69f584222c4a7e6`。
2. 以设备原 0040 bundle 为模板，只替换其内核主体；通过 `MU300_KERNEL_BUNDLE=... mu300-update boot` 安装。刷前已保存完整 `boot_b` 于设备 `/mnt/mu300-disk/boot_b-before-ntc-trace.img`，SHA-256 `40b5e38df0dd7dad343c90b138ff611a78aed0419bde5093c6f7d46a4e1e3f2f`。更新器也保存了 `prev.body`。
3. 诊断内核正常启动（构建时间 Fri Dec 18 14:01:36 UTC）。参数 `/sys/module/sc27xx_fuel_gauge/parameters/ntc_transition_trace` 默认 `N`；短时设 `Y`，保持充电器在线，用 `Fast → N/A → Fast` 各 8 秒采样；之后设回 `N`。
4. 采样后执行 `mu300-update rollback-boot` 并重启。上次核对 U30 已回到原 0040 内核（Fri Dec 18 06:23:09 UTC），诊断参数不存在，电池服务运行，配置 `MASTER=1 THERMAL=1 LIMIT=45 RESUME=44 SMART=0 RELEASE=0`，未留在诊断镜像。**本次交接时 ADB 暂未列出设备，接手者须重新核对实时状态。**

逐秒记录见此文下表；完整原始 CSV 随交接提交为 [`docs/data/ntc-0040-transition-trace.csv`](data/ntc-0040-transition-trace.csv)。

| 阶段 | `current_now` | 报告温度 | NTC raw | 说明 |
| --- | ---: | ---: | ---: | --- |
| Fast 稳定 | 约 0.81–0.93 A | 40.6–41.1 °C | 575–581 mV | 基线 |
| 刚关充 | 0.886 A | **41.8 °C** | **564 mV** | raw 已变，外部电流仍旧 |
| N/A 稳定 | 约 0 A | 40.5–40.6 °C | 561–564 mV | 稳态与 Fast 接近 |
| 刚开充 | 约 0 A | **39.6 °C** | **578 mV** | raw 已变，外部电流仍旧 |
| Fast 恢复 | 约 0.78–0.93 A | 40.6–40.9 °C | 568–583 mV | 回到基线 |

诊断日志仅在大电流变化时打印，读到：

```text
ntc_transition raw_mv=581 current_ma=868 comp_uv=563450 resistance_mohm=31
ntc_transition raw_mv=565 current_ma=0 comp_uv=565000 resistance_mohm=31
ntc_transition raw_mv=580 current_ma=519 comp_uv=569570 resistance_mohm=31
```

**重要限制**：此版诊断在 `current_ma` 变化时才打印，未必捕获温度尖峰那一次 `sc27xx_fgu_get_temp()` 调用本身；外部 CSV 的温度、电流、raw 也是顺序读取，不是原子快照。因此“FGU 平均电流滞后于 ADC”是强假设，不是最终证明。不能仅凭此数据直接把补偿输入换成 `CURRENT_BUF`。

## 新版诊断代码（已修改、未构建）

本分支待上传的 `scripts/ntc-transition-trace.py` 在触发时同时读取 `sc27xx_fgu_get_current()` 对应的 `CURRENT` 与 `sc27xx_fgu_get_cur_now()` 对应的 `CURRENT_BUF`，打印 `avg_ma`、`now_ma`、`raw_mv`、`comp_uv`。它**尚未经过 ARM 构建或设备测试**，不能直接刷入。

接手建议：先检查该脚本生成的 C 代码编译；再把触发条件扩展为 raw NTC 突变（例如相邻读数 > 8 mV）或补偿后温度突变，否则仍可能错过尖峰调用。日志必须限频、默认关闭，并避免在热保护关键路径引入长延迟。之后用相同 0040 bundle 与 boot 备份/回退流程采样。确认 `CURRENT_BUF` 是否真的比 `CURRENT` 更同步后，再提出修复；若两者都滞后，应考虑 FGU ADC 与电流采样的时间戳或切换窗口内的电流确认，而不是盲调电阻。

## 设备安全状态与回退

- 目前没有部署根治补丁。电池插件的二次确认是临时保护，不改变 FGU sysfs 温度。
- 旧 0040 bundle：`/mnt/mu300-disk/mu300-kernel-6.18-ntc-ir.tar.gz`。
- 完整 boot_b 备份路径如上；恢复优先使用 `mu300-update rollback-boot`，不要直接 `dd` 覆盖正在运行的 boot 分区。
- 任何再次刷入前核对 boot slot、PD 3A 模块和 AirSIM 音频状态；只在可访问 USB ADB 且有独立回退入口时进行。
