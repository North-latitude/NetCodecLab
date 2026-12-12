# NetCodec Lab —— 编码与校验可视化

> 计算机网络综合实验 · 计算机科学基础概念可视化
> 把「字符 → 位流 → 加校验位 → 传输出错 → 被谁发现」这条链路一步步画出来。
>
> **仓库地址**：<https://github.com/North-latitude/NetCodecLab>（GitHub，本项目未使用 Gitee）

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](#运行环境)
[![License](https://img.shields.io/badge/License-MIT-16A34A)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-113%20passed-16A34A)](tests/)
[![Stdlib](https://img.shields.io/badge/third--party-0-6B7280)](#运行环境)

---

## 1. 这个项目在做什么

数据要在网络里传输，就得先变成二进制；传的过程中又随时可能被干扰、翻掉几位。本项目用可视化把这条链路拆开给学生看：

| 模块 | 一句话 | 负责人 | 状态 |
| :--- | :--- | :--- | :--- |
| **编码工坊** | 输入任意文本，逐字符显示码点、UTF-8 / GBK 字节与位流，并把进制互转的竖式画出来 | 周恩旭 | 已完成 |
| **校验实验室** | 五种校验方案的校验位计算、组帧、接收端判定 | 高郑豪 | 已完成 |
| **信道模拟器** | 组帧后点击任意一位注入错误，接收端判定，并对比五种方案的检出能力 | 周恩旭 | 已完成 |
| **界面层** | 1360×880 主窗口 + 左侧导航 + 三个页面 | 张鑫渝 | 已完成 |

> **当前进度**：三个模块与界面已全部合入 `main`，运行 `python main.py` 即可演示。
> 算法层验收见 [`tools/verify_core.py`](tools/verify_core.py) 与 [`tools/verify_encoding.py`](tools/verify_encoding.py)。
> 逐条点验的截图见 [`docs/test-report.md`](docs/test-report.md)（T-01 ~ T-11 全通过）。

![项目结构](images/architecture.png)

---

## 2. 运行环境

| 项目 | 要求 |
| :--- | :--- |
| Python | **3.10 及以上**（开发使用 3.12） |
| 第三方库 | **0 个**，全部使用标准库（算法层不依赖任何库，界面层只用 `tkinter`） |
| 操作系统 | Windows / macOS / Linux 均可 |

确认版本：

```bash
python --version
```

不需要 `pip install` 任何东西。如果 `tkinter` 缺失（多见于 Linux），安装系统包 `python3-tk` 即可。

---

## 3. 怎么跑

### 3.1 获取代码

```bash
git clone https://github.com/North-latitude/NetCodecLab.git
cd NetCodecLab
```

### 3.2 跑算法验收（现在就能跑）

这是组长交给界面同学的「交接证据」，逐条打印 3.1 ~ 3.5 的验收结果：

```bash
python tools/verify_core.py
```

预期输出末尾：

```text
共 13 项验收，通过 13 项，失败 0 项
五个校验函数全部符合验收标准，可以交接给界面负责人张鑫渝。
```

其中包含两个关键数字：

- `3.3 CRC：123456789` 用多项式 `0x1021`、初值 `0xFFFF` → 余数 **`0x29B1`**
- `3.5 汉明码`：翻转 7 个位置中任意一位 → 伴随式（s4s2s1）的十进制值就是出错位号，取反即纠正

### 3.3 跑单元测试

```bash
python -m unittest discover -s tests -v
```

预期结果：

```text
Ran 113 tests in 0.0XXs
OK
```

### 3.4 启动图形界面

```bash
python main.py
```

> 窗口默认 1360×880（最小 1200×800），左侧导航切换三个页面，`Ctrl+1/2/3` 也能切。

### 3.5 一键全功能自查

交付前跑这一条就够了：它会逐条验证验收表 T-01 ~ T-11，再打开界面把三个页面各点一遍。

```bash
python tools/self_check.py
```

```text
共 32 项，通过 32 项，失败 0 项
```

界面部分会真的去点：输入 `Net` 解析、打开进制换算弹窗、五种校验方案各生成一次帧、
在信道模拟器里点第 3 位注入错误并确认判定翻成「检出」、跑一次批量实验。

---

## 4. 目录结构

```text
NetCodecLab/
├── main.py                # 启动入口：python main.py
├── app/
│   ├── common/            # 公共层：位串工具、全局常量、配色与控件（界面共用）
│   │   ├── bits.py        #   文本 / 字节 / 位串互转、位翻转、补零对齐
│   │   ├── config.py      #   8 位字节、默认字符集、输入上限等常量
│   │   ├── theme.py       #   配色与字体常量
│   │   └── widgets.py     #   位串条、步骤表、卡片等公共控件
│   ├── core/              # 算法层：五种校验 + 编码 + 进制 + 信道（纯函数）
│   │   ├── parity.py      #   奇偶校验（一维）
│   │   ├── matrix.py      #   二维奇偶校验（行列定位纠错）
│   │   ├── crc.py         #   CRC 模 2 除法（逐位竖式，不用查表）
│   │   ├── checksum.py    #   Internet 校验和（RFC 1071）
│   │   ├── hamming.py     #   汉明码 (7,4) 编解码
│   │   ├── encoding.py    #   字符编码拆解（UTF-8 / GBK / 位流）
│   │   ├── convert.py     #   进制互转（按权展开 / 除基取余）
│   │   └── channel.py     #   组帧、注入错误、五方案对比、批量统计
│   └── views/             # 界面层：主窗口 + 三个页面
│       ├── main_window.py
│       ├── encoding_view.py
│       ├── checksum_view.py
│       └── channel_view.py
├── tests/                 # 单元测试（113 个用例）
├── tools/
│   ├── verify_core.py     # 校验算法命令行验收
│   ├── verify_encoding.py # 编码 / 进制 / 信道命令行验收
│   └── self_check.py      # 全功能自查：算法 19 项 + 界面 13 项
├── docs/
│   ├── git-conflict.md    # 合并冲突演练记录
│   └── test-report.md     # 功能测试记录（T-01 ~ T-11 截图）
├── images/                # 文档配图（架构图、帧结构、界面设计稿）
├── Project_Requirements_and_Design.md
├── AI_Prompts_Log.md
├── LICENSE                # MIT
└── README.md
```

**分层原则**：算法层不 `import tkinter`，界面层不重写算法。界面只调用 `app.core` 暴露的函数，把返回的 `steps` 照着画出来。

---

## 5. 接口说明（交给界面的五个函数）

约定：**所有函数都返回同一个结构的字典**，界面不用写 `try/except`。

```python
{
    "ok":      True,                 # 是否成功；False 时看 message
    "result":  ...,                  # 具体结果（各函数不同）
    "steps":   [{"title": "...",     # 这一步在算什么（一行标题）
                 "detail": "..."}],  # 具体过程（一行说明）
    "message": "人类可读的一句话结论",
}
```

| 函数 | 输入 | 关键返回 |
| :--- | :--- | :--- |
| `parity_encode(bits, mode)` | 数据位串、`'even'`/`'odd'` | `result['frame']` 整帧 |
| `parity_check(frame, mode)` | 收到的帧 | `detected` 是否发现错误 |
| `matrix_encode(data, rows, cols)` | 数据、行列数 | `result['matrix']` 二维方阵 |
| `matrix_check(matrix)` | 收到的方阵 | `error_pos` 行列坐标、`corrected` 纠正后的方阵 |
| `crc_encode(bits, poly, width, init)` | 数据与多项式参数 | `result['crc_hex']`、`result['frame']`、逐步中间余数 |
| `crc_check(frame, ...)` | 收到的帧 | `detected`、`result['remainder_hex']` |
| `inet_checksum(data: bytes)` | 字节串 | `result['checksum_hex']`、每一步累加值 |
| `inet_verify(frame: bytes)` | 带校验和的帧 | `detected`、`result['sum_hex']`（应为 `0xFFFF`） |
| `hamming_encode(bits)` | 数据位串 | `result['frame']` 7 位一组的码字 |
| `hamming_decode(bits)` | 收到的码字 | `syndrome`、`error_pos`、`corrected_frame` |

示例：

```python
from app.core import crc_encode, hamming_decode

frame = crc_encode("00110001", poly=0x1021, width=16, init=0xFFFF)
print(frame["result"]["crc_hex"])      # 0x...
for step in frame["steps"]:            # 界面直接灌进“步骤表”
    print(step["title"], step["detail"])
```

---

## 6. 团队分工

| 姓名 | 角色 | 负责内容 | 分支 |
| :--- | :--- | :--- | :--- |
| **高郑豪** | 组长 / 核心开发 | 五种校验算法、单元测试、仓库管理与代码审查、冲突演练、README | `feature/core-*` |
| 周恩旭 | 编码与信道 | 字符编码拆解、进制转换、信道注入错误与方案对比 | `feature/encoding` |
| 张鑫渝 | UI 开发 | Tkinter 主窗口、主题与公共控件、三个页面 | `feature/ui` |
| 郑婉欣 | 文档与测试 | 设计文档、截图、`AI_Prompts_Log.md`、功能测试清单 | `feature/docs` |

---

## 7. 协作流程

```text
main（受保护，只能通过 PR 合入）
 ├── feature/core-parity    高郑豪  奇偶校验
 ├── feature/core-matrix    高郑豪  二维奇偶校验
 ├── feature/core-crc       高郑豪  CRC
 ├── feature/core-inet      高郑豪  Internet 校验和
 ├── feature/core-hamming   高郑豪  汉明码
 ├── feature/encoding       周恩旭  字符编码与进制转换
 ├── feature/ui             张鑫渝  界面
 └── feature/docs           郑婉欣  文档与截图
```

1. 从 `main` 切出 `feature/*` 分支；
2. 本地开发并自测（`python -m unittest discover -s tests`）；
3. `git push` 后在 GitHub 发起 Pull Request，写清改了什么、怎么验的；
4. 组长做 Code Review，**不通过就打回**，通过后合并并删除分支；
5. 冲突处理记录见 [`docs/git-conflict.md`](docs/git-conflict.md)。

提交信息规范：`feat(core): 奇偶校验`、`fix(core): CRC 初值处理`、`docs: 补充验收记录`。

### 7.1 已完成的 Pull Request

| PR | 分支 | 内容 | 结果 |
| :--- | :--- | :--- | :--- |
| #1 | `feature/core-parity` | 奇偶校验 | 已合并 ✅ |
| #2 | `feature/core-crc` | CRC 模 2 除法 | 已合并 ✅ |
| #3 | `feature/core-inet` | Internet 校验和 | 已合并 ✅ |
| #4 | `feature/core-hamming` | 汉明码编解码 | 已合并 ✅ |
| #5 | `feature/core-api` | 统一算法层出口 + 命令行验收脚本 | 已合并 ✅ |
| #6 | `feature/core-matrix` | 二维奇偶校验 | 已合并 ✅ |
| #7 | `feature/conflict-a` | 默认字符集改为 UTF-8 | 已合并 ✅ |
| #8 | `feature/conflict-b` | 默认字符集改为 GBK（与 #7 同一行，**产生冲突**） | 冲突已解决后合并 ✅ |
| #9 | `docs/leader-handover` | README、AI 记录、冲突演练记录 | 已合并 ✅ |
| #10 | `feature/encoding` | 字符编码拆解、进制竖式、信道模拟与批量对比 | 已合并 ✅ |
| #11 | `feat/ui` | 主窗口、主题与公共控件、三个页面（与 #10 在 `app/core/` 上**产生冲突**） | 冲突已解决后合并 ✅ |
| #12 | `docs/sync-progress` | README 进度、测试数量与窗口尺寸对齐实际 | 已合并 ✅ |
| #13 | `docs/readme-roles` | README 分工调整，README 改由组长负责 | 已合并 ✅ |
| #14 | `feat/ui` | 修正奇校验缺失、进制竖式与批量实验（再次与 `app/core/` 冲突） | 冲突已解决后合并 ✅ |
| #15 | `fix/base-convert` | 进制换算恢复 2 / 8 / 10 / 16 任意互转 | 已合并 ✅ |
| #16 | `test/self-check` | 新增全功能自查脚本 `tools/self_check.py`（32 项） | 已合并 ✅ |
| #17 | `main` → `feature/encoding` | 分支方向开反（把 main 合回功能分支） | 已关闭，内容均已在 main |
| #18 | `docs/encoding-log` | AI 记录补充 04–06（周恩旭） | 已合并 ✅ |
| #19 | `feature/docs` | 功能测试截图 + AI 记录 07–12 + `docs/test-report.md` | 冲突已解决后合并 ✅ |
| #20 | `feat/ui` | 三页加入逐步演示控制条（上一步 / 下一步 / 自动播放） | 已合并 ✅ |
| #21 | `feat/ui` | 校验页矩阵化与术语说明，信道页矩阵与编号调整 | 已合并 ✅ |
| #22 | `feat/ui` | 计算步骤细节展开：汉明码逐组伴随式、CRC 三步判定 | 已合并 ✅ |
| #23 | `feature/docs` | 验收截图更新为当前界面（`T-01` ~ `T-11-2`） | 已合并 ✅ |

> 共 23 个 Pull Request：22 个合并、1 个（#17）因方向错误关闭。合并后删除对应分支，`main` 始终受保护。



---


## 8. 开源协议

本项目使用 [MIT License](LICENSE) 开源。

---

## 9. 参考资料

- Andrew S. Tanenbaum, *Computer Networks*（第 5 版）第 3 章 数据链路层
- J. Postel, **RFC 1071** — *Computing the Internet Checksum*
- 课程讲义《计算机科学基础》第 2 章 数据表示与编码
