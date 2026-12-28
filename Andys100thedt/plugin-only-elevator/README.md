# 第三卷扬试验间

**Paper 26.2 #133 · 原版 Java 26.2 · 仅插件与资源包。**

**从最新的三站试验开始，双击 [ThreeStops.cmd](ThreeStops.cmd)。** 升降台从地坪出发去检修桥，演示脚本会在途中发出一次西廊呼叫。等侧门打开，可以下车，或留在台上继续上桥。想知道再晚一刻呼梯会怎样，打开[西廊呼梯对照](docs/stops.html)。

**M 台两种上行节奏、两种中层标高，双原版主测共 54 段、108 人次。** 两人都满血到站，行程内没有骑乘或玩家传送事件。第二名乘客拒收资源包，并额外增加 250 毫秒往返延迟。上行跨过支撑接缝时，插件会核实并接受一部分原本被 Paper 判为碰撞的移动请求。详见[接缝处理](docs/multistop.md#为什么横移会让整台机器停住)与[实测表](docs/multistop.md#双原版主测)。

![M 号三站卷扬台从西廊开门，两位原版乘客在台上](docs/images/m_pickup.webp)

| 想试的事 | 本机入口 | 记录 |
|---|---|---|
| 三站、越站与途中接人 | [ThreeStops.cmd](ThreeStops.cmd) | [M 的玩法、实测和限制](docs/multistop.md) |
| 乘慢速液压台上桥 | [Play.cmd](Play.cmd) | [五台对照](docs/results.md) |
| 从停用的货梯井绕路恢复供油 | [Inspect.cmd](Inspect.cmd) | [检修路线](docs/level3.md) |
| 从仍在上升的悬吊台下穿过 | [Crossing.cmd](Crossing.cmd) | [F 台横穿试验](docs/gantry.md) |
| 试验更快的 M 间歇上行 | `python tools/quick_ascent.py` | [快速间歇原型](docs/quick-ascent.md) |

一次只开一个，退出游戏会自动停服。

主试验间里，一楼的五个门都通往楼上的检修桥。我想知道，门关上以后，哪种电梯真的能托着人走，哪种只是看起来在走。

我的选择是 **A 做封闭货梯，E 做有人能看见升降过程的设备台**。如果某段路断电后仍要能走，就保留西边的旧井或东边的检修梯。E 的台面有真实碰撞，能托起两名玩家和一枚散落的铁锭。它的下面有实心的支撑范围，不能当悬空吊桥使用。若下方还要留一条路，去隔壁看看 [F 号悬吊台](docs/gantry.md)。

两份原版客户端在五台设备上跑了 **84 趟，168 人次全部满血到站**。E 台的 36 趟都有一枚能自由下落的铁锭一起到站。旧版间歇上行时有一名乘客被服务器判定悬空而断线，改用[随平台逐层伸缩的实心底座](docs/results.md#一次掉线改变了底座)后，在保留禁飞的前提下通过了复测。

**能把自己带上去的货物交给另一个人吗？** [另一次连续运输](docs/results.md#四人连续运送一组木桶)只在开始时放上一组 3 个木桶的掉落物。四名原版乘客站在四角，一人增加 250 毫秒往返延迟，另一人拒收资源包。连续 13 趟，途中没有复位或重新安排站位。最后在检修桥放开拾取限制，乘客收到了全部 3 个木桶。

**最能说明问题的是另做的六次落体对照。** 等 E 空载发车，再同时撤去两个原版玩家脚下的半砖。正上方的人被台面接住，继续升到 Y68.5。站在旁边的人落到 Y64，损失 1 点生命值。两人交换位置，三档分别复测，结果一致。

![两名原版乘客站在上升中的 E 台上，旁边是检修桥](docs/images/side0_riders.webp)

[五台实测和局限](docs/results.md) · [F 台横穿试验](docs/gantry.md) · [逐刻对照页](docs/replay.html) · [F 台动态剖面](docs/crossing.html) · [接回 Level 3 的建议](docs/level3.md) · [全部行程表](docs/evidence/trips.csv) · [实测原始记录](docs/evidence/traces.zip)

**想先看效果，打开本机的 `build/verification/`。** `pickup.mp4` 从检修员的视角记录了去西廊呼梯、挡门、加入两名原版乘客的行程和直达回程。全长 66.70 秒，见[画面与时间点](docs/multistop.md#人在门口看见什么)。大约一分钟的 `rides.mp4` 把七次第一人称上行剪到了一起，右下角是乘客的本地脚底高度。只想看 E 可以跳到 29.20 秒。双人往返按常速、慢速、间歇档分别为 `side0.mp4`、`side0-slow.mp4` 和 `side0-pulse.mp4`。第一人称由 Observer 试验入口拍摄。双人录像由它在地面拍摄，两名乘客均从官方原版入口进入。

**想看旧井与阀室在什么地方，打开同目录的 `tour.mp4`。** 这是检修员从大厅出发、步行登上检修桥、操作手轮、会合另一位原版乘客、一起下楼再走回起点的连续实录。全长 1 分 46 秒，见[路线与时间点](docs/level3.md#先走一趟)。同目录里还有 44 秒的 `traverse.mp4`，从地面拍下 F 载着两名原版乘客上升、检修员从台下横穿，以及平台等人走出才下行的过程。

逐刻对照页可直接双击打开，保留同目录的 `replay.js` 和 `evidence/series.js` 即可。选择一台电梯，点「跳到最大差值」可看到哪位乘客在哪一刻最偏离台面。想看为什么 C 的高度差有时恰好为零，打开[第一级校位](docs/replay.html#bay=C&scenario=stock-250ms&from=0&tick=6)，再点「下一次校位」。

## 三分钟走一趟

**想坐三站梯，双击 [ThreeStops.cmd](ThreeStops.cmd)。** 先站在原地。西廊插站后会等 7 秒再关门，留在门口会继续等。到桥面后转身，面向轿厢后墙，按「0 地坪」回程。想试每推一次停三刻的上行节奏，运行 `.\ThreeStops.cmd --multi-pulse`。自备原版客户端时用 `python lab.py server --offline --multi` 启动，进服后输入 `/multilift`。

**只晚一刻，乘坐顺序就会变。** 在 PowerShell 里分别运行 `.\ThreeStops.cmd --west last` 与 `.\ThreeStops.cmd --west late`，每次都留在台上。第一趟会先接西廊，第二趟先送你上桥，停靠后才返回西廊。见[实机与等待时间](docs/multistop.md#西廊呼叫)。

**想先坐一趟，双击 [Play.cmd](Play.cmd)。** 这台机器已有所需的游戏文件和构建缓存。等程序打开窗口、进入游戏，第一趟会自动从地坪升到检修桥。站稳后往东走就能去阀室。想试间歇上行，也可以在项目目录执行 `python play.py --offline --ride pulse`。

**想自己找路，双击 [Inspect.cmd](Inspect.cmd)。** 你会收到一张检修单。起点在大厅，E 台有电，供油阀关着。面对五台设备，向左走到旧井，爬过停在半途的轿厢。过桥去找手轮，恢复供油后把 E 叫到楼上，乘它下楼。全程只需要走路、转向和右键操作。需要看路时，参照[检修路线图](docs/images/circuit.svg)。

**想从运动中的升降台底下穿过，双击 [Crossing.cmd](Crossing.cmd)。** 从西廊看 F 台上升，等两侧铜格栅打开，向前走到正下方。输入 `/gantry call 0` 叫它下来。站在原地时平台会等你，走出东门再回头看。用 `/gantry` 去正门坐一趟。这个入口另外加载 F 试间。`ThreeStops.cmd` 另外加载 M 试间。两者各占一个区块，可以在手动开服时同时加 `--gantry --multi`。

四个入口都会启动本机试验服，用独立目录 `.local/LiftVisitor` 启动官方原版客户端，自动接受这个试验服的资源包。`Play.cmd` 会在发车前把你放到 E 台上，约 3 秒后呼梯。第一次先站好，环视四周。到站后从开门的一侧跨过黄黑线，就上了桥。`Inspect.cmd` 只布置初始状态并在聊天栏发出提示，路线和操作都由你决定。关闭游戏窗口时，试验服自动停止并恢复参观前的停层与开关。想从大厅开始并保留自己的设置，可直接执行 `python play.py --offline`。

**想从自己的启动器进入，单独开服。** 以下两行在 PowerShell 中执行。所有入口共用同一个本机试验服，一次只开一个。

```powershell
Set-Location -LiteralPath 'D:\Inspiration\Andys100thedt\plugin-only-elevator'
python lab.py server --offline
```

1. 等控制台出现 `LAB_READY` 和 `Done`，用**未装模组的 Minecraft Java 26.2** 加入 `127.0.0.1:25672`，允许服务器资源包。资源包只负责金属踏板、卷帘、标尺、护套、警示纹和手轮等外观。
2. 输入 `/lift E` 到地坪。门左侧是电闸，右侧是本层呼梯按钮。若平台停在上层，按右侧按钮并让开门口。门完全打开后，越过黄黑线，走到台面中间。
3. 看向里侧带刻度的立柱，右键「上行」下方的石按钮，或输入 `/lift ride`。上升时可以转身，尝试横移，观察地上的铁锭。平台有三面敞开，走出边缘会真的掉下去。停稳后输入 `/lift speed E slow`，再搭一趟。回到地坪改为 `/lift speed E pulse`，上升时试按空格。
4. 到上层等门打开，走出轿厢，**向东走**。穿过砖墙，右键红色手轮中心。回头试着呼梯，再把手轮复位。想看另一条路，去 `/lift old`，面向梯子持续前进，登上停住的轿厢，继续爬第二段，向右再折回检修桥。
5. `/lift exit` 可随时回大厅。结束时在**服务端控制台**输入 `stop`。下次启动会记住停层、电闸和供油阀。

| 从西向东看五座梯口和检修桥 | 从 E 台看内侧的上行按钮 |
|---|---|
| ![地坪的五座梯口与检修桥](docs/images/hallwide.webp) | ![标尺柱上的上行按钮](docs/images/inside.webp) |

## 五种升降方式与两座独立试间

| 台号 | 试验内容 | 高差 | 乘客实际经历 |
|---|---|---:|---|
| A 封闭货梯 | 相同的两个房间 | 5 格 | 关门后整体转移一次，保留各人的相对位置和朝向。适合看不见井道的地点。 |
| B 导轨吊笼 | 每人一个隐形 Display 座位 | 4.5 格 | 同步升降，途中不能自由走动，到站解除骑乘并校位一次。 |
| C 步进平台 | 真实半砖，九级 | 4.5 格 | 上行逐级给速度并放砖，下降靠重力。跳跃或延迟较高时可能需要多次纠偏。 |
| D 悬浮平台 | 临时重力和一次初速度 | 4.5 格 | 匀速段没有实体踏板。用于比较运动效果，跳跃受限，落地前有兜底。 |
| E 液压升降台 | 两段缩放后的潜影贝碰撞箱和实心伸缩底座 | 4.5 格 | 上推、下落和交接依靠原版碰撞。正常行程无骑乘、玩家传送或速度注入，能从侧面踏上或走下。 |

**F 悬吊台另作交叉通道试验**，没有计入上面的 84 趟。它让九只原尺寸潜影贝托住一块 3×3 的台面，逐层交接。台面升到 +3 格时就能放行下面的行人。下行前先确认下面和门边都已清空。使用自己的启动器时执行 `python lab.py server --offline --gantry`，进服后输入 `/gantry west` 和 `/gantry call 1`。参见[原理、实测与失效边界](docs/gantry.md)。

**M 三站卷扬台**把上下两处正门、夹层侧门和台下横向通路放到同一座井里。它和 F 分开构建、单独计数。两种中层停靠高度为 Y66 和 Y66.5，西廊候梯面固定在 Y66.5。见[调度、接缝碰撞和两次紧停](docs/multistop.md)。

想继续试更短的间歇上行，可以运行隔离快速原型。它不会改写默认构建或历史证据。

主试验间桥西段高 5 格，东段高 4.5 格，半格落差可以直接走过。E 上行时短按方向键可能没有位移，按跳跃也不保证起跳。电闸或阀门切断时，尚未出发的电梯重开门，已经出发的电梯完成当前行程后停用。两条实体梯都不依赖供电。

**在检修桥上能近看同伴时，我会给 E 选慢档。** 常速从呼叫到开门大约是上行 6.4 秒、下行 8.2 秒，慢速分别是 9.45 秒和 9.55 秒。在第二位乘客额外增加 250 毫秒往返延迟的对照中，旁观端记录到他的脚底与显示台面的最大高度差，上行从 0.723 格降到 0.290 格，下行从 0.631 格降到 0.428 格。每档各跑一个往返，仍能看到短时错位。

**想试上升时跳起来，可以切到间歇档。** 它每 4 刻上推一次，期间让角色有时间重新落地。上行约 12.4 秒，下行沿用慢档。辅助按键试验里，间歇上行 12 次都跳起来了，常速是 4 次，慢速是 3 次。代价是能感到每次停顿，长按横移的距离也更短。详见[同一组按键的对照](docs/results.md#相同输入复测)。

| 指令 | 作用 |
|---|---|
| `/lift`、`/lift status` | 查看路线，或读取楼层、门锁、供能、乘客位置和临时实体数 |
| `/lift A` … `/lift E`，后加 `0` 或 `1` | 到地坪或检修桥的梯口。此命令只为参观定位 |
| `/lift call E 0`、`/lift call E 1` | 等价于相应楼层的外呼按钮 |
| `/lift ride` | 人站在已停稳的平台上时发往另一层 |
| `/lift speed E normal`、`slow`、`pulse` | E 台切换常速、慢速或间歇上升。只在停稳开门且没有呼叫时接受。重启或复位后恢复常速 |
| `/lift power E off`、`/lift power E on` | 操作地坪电闸。也支持 A 到 D |
| `/lift valve`、`/lift valve close`、`/lift valve open` | 到供油阀室，或直接切换 E 台的供油 |
| `/lift ladder`、`/lift old`、`/lift exit` | 东梯、西侧旧井、大厅 |
| `lift reset E 0` | 控制台或 OP 恢复指定台的停层与供能，会中断这一台的行程 |

## 开发和复跑

- 需要 Python 3.11+ 和 JDK 25。仓库带 Gradle 9.4.1 Wrapper。脚本先读 `LIFT_JDK`、`JAVA_HOME` 和本机 Gradle 缓存。构建用 Paper API，服务端插件不依赖客户端、ProtocolLib 或 NMS。
- 第一次从 Git 检出时先运行 `python lab.py prepare`。脚本可读 `PAPER_SOURCE`（本机默认为 `D:\ChoTenTech\run`）里版本匹配的运行库、Paper 与 Mojang 缓存，否则下载固定校验值的 Paper。新环境需要自行阅读并接受 [Minecraft EULA](https://aka.ms/MinecraftEULA)，提供本机的 `run/eula.txt`，再执行 `python lab.py server`。只有依赖已缓存时才加 `--offline`，它只约束 Gradle 解析依赖。
- `python lab.py build --offline` 构建、跑单测并把资源包嵌入插件。`python lab.py deploy --offline` 同时核对内嵌包与独立 ZIP 并部署。已构建时可用 `python lab.py server --skip-build`。若要直接使用 Gradle Wrapper，在 PowerShell 里先运行 `$env:JAVA_HOME = python -c "import lab; print(lab.jdk())"`，再运行 `.\gradlew.bat --offline test`。本机有旧版 Java，使用 `lab.py` 可自动选择 JDK 25，无需修改系统设置。
- **只复核记录**可以执行 `python tools/check.py`，只用 Python 标准库，读取仓库中的实测归档，核对乘客、到站、干预次数、对照组和逐刻对照页。加 `--build` 可验证本机构建与采样构建的校验值是否一致。
- 官方客户端可以从自己的启动器加入。可选的**本地验收程序**用 Windows x64 上已安装的原版 26.2，默认读取 `D:\.minecraft`，可用 `MC_HOME` 指向别处。`python vanilla.py --verify` 检查发布清单、客户端、适用的库和资源索引。缺失的官方库会缓存到项目的 `.local/`。`python vanilla.py 1` 会在自己的游戏目录中启动第一个原版窗口。测试名字和离线参数只用于回环服，不读启动器账户。
- `.\ThreeStops.cmd --check` 自动乘 M 停西廊再到桥面，校验两段乘坐和聊天提示。`.\Play.cmd --check` 用独立访客跑一趟，校验开门到站后退出。`.\Inspect.cmd --check` 校验大厅位置、检修单送达和供油隔离后退出。`.\Crossing.cmd --check` 验证原版访客进入西廊并收到提示，服务端核对 F 台上行和下方通道净空。直接双击任一入口时没有 `--check`，可以自由游玩。首次在另一台机器使用前，需要按上面的步骤准备 Paper、接受 EULA、构建并确认客户端路径。
- 先停掉手动开的试验服，再运行下面的自动测试。脚本自行启动和关闭 Paper 及其创建的测试窗口，结束时恢复测试前的停层与开关文件。需要可用的图形桌面。自动验收的两个客户端都直接进入官方 `net.minecraft.client.main.Main`，键鼠与本地高度取样另用 `walk.py`。
- `python tools/skins.py` 用 Pillow 重绘资源包的原创贴图，平时无需运行。`python tools/evidence.py` 在全部结果齐全时用 Pillow 重新导出当前构建的数据和截图。[间歇原型](docs/evidence/pilots.zip)、[底座修复前后对照](docs/evidence/support.zip)、[按键验收的浮点误差](docs/evidence/precision.zip)与 [F 台先导试验](docs/evidence/gantry-pilot.zip)属于固定的历史记录，复跑时不会覆盖它们。`--burst`、`--film` 额外需要 FFmpeg。双人旁观测试需要同时运行三个游戏窗口，服务端与乘客的测试和本地取样可以单独复跑。

```powershell
python verify.py --offline --cycles 3 --extended
python verify.py --skip-build --mixed
python verify.py --skip-build --rtt 120
python verify.py --skip-build --rtt 250
python drop.py --skip-build
python walk.py --skip-build --burst
python walk.py --skip-build --only motion --rtt 250
python walk.py --skip-build --only taps
python walk.py --skip-build --only held
python watch.py --skip-build --film
python watch.py --skip-build --rtt 250
python route.py --skip-build
python recovery.py --skip-build
python freight.py --skip-build
python crossing.py --skip-build
python traverse.py --skip-build
python overhead.py --skip-build
python tools/evidence.py
# M 在独立试间复测，详见 docs/multistop.md
python tools/check.py --build
```

上面是 A 到 F 的复测命令。M 的三站、步行、故障和移动验收见[单独复跑](docs/multistop.md#单独复跑)。`tools/check.py` 会一起校验仓库里的三份插件记录。只想验证自己改过的机械时，可以选一台单跑，例如 `python verify.py --offline --bays E --speed pulse --rtt 250 --cycles 3`。指定台号后会生成独立报告，方便和主试验比较。启动时都要用项目目录里的 `run/`，不要换成已有的正式服。

- [route.py](route.py) 做连续通行试验。Observer 扮演检修员，另一份原版客户端在地坪等候。
- [recovery.py](recovery.py) 做故障试验。它会在专用场地内主动复位 B 和 D，移除 E 本次行程的一只支撑实体，并另找一次上行中途正常关服。这里预期会看到一次 `Emergency stop E`。
- [freight.py](freight.py) 用四份原版客户端和一组额外的掉落物跑连续运输。只在开始时安排一次站位，期间不复位。复跑这一项请给四个游戏窗口和 Paper 留出约 9 GB 可用内存。
- [crossing.py](crossing.py) 用三份原版客户端检查 F 台乘降与通道联锁。[traverse.py](traverse.py) 用两份原版客户端载人，另用 Observer 走通道、乘梯、爬梯并操作四只按钮。要同时录制行人视角，执行 `python traverse.py --skip-build --film`。
- [overhead.py](overhead.py) 用三份未修改的客户端验证 F 台[上面载人、下面有人时的停机处理](docs/gantry.md#台下有人时发生故障)。预期会有一次 `F emergency stop`。随后重启 Paper，让刚才在下面的人乘坐一次往返。
- 可选的 `python compare.py --skip-build` 使用 Observer 记录七次第一人称上行。`python route.py --film --skip-build` 另录完整的检修路线，保留原本的通行记录。录制需要 FFmpeg、Pillow、Windows 微软雅黑和 Consolas 字体。前者预留约 3 GB 临时空间，后者预留 8 GiB。只录空载 E 可用 `python walk.py --skip-build --only film`。

## 目录与边界

| 位置 | 内容 |
|---|---|
| [src/main/java](src/main/java/top/choten/inspiration/lift) | 门控、调度、五种行程、试验场和本地资源包服务 |
| [src/gantry/java](src/gantry/java/top/choten/inspiration/gantry) | 可选的 F 台，独立构建为 `build/libs/GantryLab.jar`，使用同一个资源包 |
| [src/multi/java](src/multi/java/top/choten/inspiration/multi) | 可选的 M 台，独立构建为 `build/libs/MultiStopLab.jar`，与 F、主试验间共用资源包 |
| [src/test/java](src/test/java/top/choten/inspiration) | A 到 E 的 16 项控制与运动测试，F 的 5 项交接、净空和门锁测试，以及 M 的 16 项路线、调度与接触测试 |
| [pack](pack) | 格式 88.0 的资源包源码。仅对带指定 CustomModelData 字符串的展示物品换模型 |
| `build/libs/LiftLab.jar`、`build/distributions/lift-lab-26.2.zip` | 本机构建产物 |
| `run/plugins/LiftLab/traces/` | 每趟的逐刻 CSV。`config.yml` 在其上一级 |
| `run/plugins/MultiStopLab/` | M 的 `traces/` 行程和 `contacts/` 移动事件判定 |
| `build/verification/` | 自动验收 JSON、控制台记录、三站接人 `pickup.mp4`、检修路线 `tour.mp4`、台下通行 `traverse.mp4`、第一人称对照 `rides.mp4`、双人实录 `side0.mp4`、`side0-slow.mp4`、`side0-pulse.mp4` 和空载实录 `e-trip.mp4`、`e-trip-540.mp4` |
| `.local/` | 隔离的测试客户端目录、截图、采样和官方库缓存 |

**这是会重建场地的专用试验服。** 插件每次加载都会重写 `lift_lab` 内指定范围，主场地最远到 X −32…40、Y 60…75、Z −6…13。启用 F 还会重建 X 48…62、Y 63…74、Z 2…14。启用 M 会重建 X 64…79、Y 63…74、Z 2…15。它会检查系统标记、世界名、版本、回环地址和试验目录标识。试验角色用冒险模式，保留摔落伤害，`allow-flight=false`。两处监听为 `127.0.0.1:25672` 和 `127.0.0.1:25673/lift.zip`，延迟试验临时使用 `127.0.0.1:25674`。离线模式只适用于这台机器，勿对公网开放，也勿把这个 JAR 塞进正式世界。

源码、小份证据与原创贴图放在 Inspiration。游戏文件、世界、构建物、完整录像和玩家目录均由本目录的 [.gitignore](.gitignore) 忽略。
