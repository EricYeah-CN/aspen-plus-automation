# Dryer (SHORTCUT) 模拟经验与教训

> 范围：仅沉淀 Dryer（快捷 SHORTCUT 模式）模拟相关的机制、bkp 记录格式、COM/bkp 字段可达性、温度单位等经验。
> 来源：本地帮助（`Aspen Plus V11.0/HtmlHelp/Subsystems/dryer`、`apunitop`）、`examples/case14_solids_drying_screening.py` 蓝图、官方示例 `Fertilizers/Potash/CrystallizationAndDrying.bkp` 交叉验证。

---

## 1. 最关键约束：快捷 Dryer **只蒸发 CISOLID 子流中的水分组分**

本地帮助明确：快捷 Dryer 模型的机制是"将 CISOLID 子流中的 moisture components 转移到 MIXED 子流"，其出口水分（EXITMOIST）规格**只接受 CISOLID / NC 子流**作为混合相规格对象。

**后果**：若湿料（滤饼）的自由液体位于 **MIXED 子流**，快捷 Dryer **无法干燥它**——水分规格形同虚设、模块行为不像干燥器。
- 已验证佐证：在 `v11_crystallizer_recycle_flowsheet.py` 模板结果中，CFuge SOLIDS-SEP 的滤饼产品 `kg/h_MIXED`（夹带母液）远大于 `kg/h_CISOLID`（纯晶体）——即 CFuge 滞留液默认落在 MIXED，而非 CISOLID。

**解法（任选其一，核心是把液体放进 CISOLID）**：
- (a) 在上游把夹带母液建模进 **CISOLID 子流**（例如写进 Crystallizer 的化学计量 STOIC，或在固体流中让液体位于 CISOLID），使 EXITMOIST 有作用对象；
- (b) 选用会把滤饼水分报在 CISOLID 的 CFuge 模型/类型；或在 Dryer 前插入固体流处理步骤，把液体搬移到 CISOLID。

**铁律**：接 Dryer 之前，先确认湿料的液体究竟在哪个子流。液体在 MIXED 时，Dryer 的湿分规格毫无意义。

---

## 2. 必填声明 —— MOIST-COMPS（bkp 注入，COM 不可达）

水分组分（如 WATER）必须在 Setup | Solids 声明为 `MOIST-COMPS`。该节点**不可靠地 COM 可写**，用 bkp 文本手术注入。

**精确记录（已验证正确落在 `? PROPERTIES MAIN ?` 之前）**：
```
? COMPONENTS MOIST-COMPS ? ; \ MOIST-COMPS COMP = (WATER) \ 
```

**锚点坑**：文件中 `? PROPERTIES MAIN ?` 是**跨行折行**的（`? ` 行尾 + 换行 + `PROPERTIES MAIN ?`），直接对该字面量做正则会失败。改用其前唯一锚点：
- `"DEF-STREAM" SCLASS = MIXCISLD \ `（DEF-STREAM 的流类别行），把 MOIST-COMPS 紧插在该行**之前**。
- **不要**回退到 `GPROPERTIES` 锚点——那会插进 PROPERTIES 段内部，损坏文件。

---

## 3. Dryer 块记录（bkp 注入）

- 端口（`references/block_ports.json`）：`FEED(IN) / GAS(IN) / PRODUCT(OUT) / EXHAUST(OUT)`。
- `DRYER-TYPE = SHORTCUT` 与 `OPERATION TEMP/PRES` 可通过 COM 写（`\Data\Blocks\DR1\Input\DRYER_TYPE`、`...TEMP`、`...PRES`）。`DRYER_TYPE` 接受字符串 `"SHORTCUT"`（若被拒可试 `"SHORT-CUT"`）。
- `EXITMOIST`（真正的出口湿分规格）在 V11 **COM 不可达**，必须 bkp 注入：
```
? BLOCK DRYER DR1 ? ; SET1 ; \ OPERATION PRES = 1.01325 <20> <5> TEMP = 105. <22> <3> DRYER-TYPE = SHORTCUT \ \ EXITMOIST COMP-ID = WATER SUBS-ID = CISOLID EX-MASSFRAC = 0.001 <0> <0> \ 
```
  - `SUBS-ID` **必须是流类别中实际存在的 CI 类子流**（MIXCISLD 下为 `CISOLID`；示例中亦见 `CISLD1`、`CIPSD`）。必须与真正持有液体的子流一致（见 §1）。
  - `COMP-ID` = 水分组分（Potash 示例用 `WATER`；case14 蓝图用 `H2O` — 两者皆可，`WATER` 为标准形式）。
  - `EX-MASSFRAC` = 固体中剩余湿分目标质量分数（如 `0.001` = 除去 99.9% 的水）。
- **OPERATION 记录换行坑**：当 `DRYER_TYPE` 经 COM 写入后，OPERATION 行变成 `TEMP = 105. <22> <3> ` **带行尾空格**，随后换行、下一行行首才是终止符 `\`。以 `TEMP = 105.0* <22> <3> \ ` 为锚点的正则会**失败**，需容忍：
  - 模式：`TEMP = 105\.0* <22> <3>[ ]*\r?\n\\ `，在该 `\` 之前插入 `EXITMOIST ...`；
  - 或更稳妥：以稳定的 `DRYER-TYPE = SHORTCUT` 令牌为锚，或在 OPERATION 记录终止符后插入。

---

## 4. 块参数的温度单位 = °C

与 Crystallizer 块 PARAM 一致：块记录上的单位码 `<22> <3>`（如 `OPERATION TEMP = 105. <22> <3>`）表示 **°C，不是 K**。（流股温度用同码存的是 K；块参数在同码下是 °C —— 已用 Crystallizer 母液浓度交叉验证。）故 `TEMP = 105. <22> <3>` = 105 °C。跑完后用产品/出口温度反查是否与设定相符。

---

## 5. COM 可达性速查（V11）

| 字段 | COM 可写？ | 备注 |
|---|---|---|
| DRYER_TYPE (Input) | ✅ | 字符串 `"SHORTCUT"` |
| OPERATION TEMP / PRES (Input) | ✅ | 单位码 `<22><3>` = °C |
| MOIST-COMPS (Setup\|Solids) | ❌ 用 bkp | 见 §2 |
| EXITMOIST (块记录) | ❌ 用 bkp | 见 §3 |

---

## 6. Dryer 建模检查清单

- [ ] 湿料液体在 MIXED 子流？→ Dryer 干燥不了，先搬移到 CISOLID（§1）。
- [ ] MOIST-COMPS 是否已声明且在 PROPERTIES 之前（§2 锚点）？
- [ ] EXITMOIST 的 `SUBS-ID` 是否是真正持有液体的 CI 类子流（§1、§3）？
- [ ] 块 `TEMP` 用的是 °C 而非 K（§4）？
- [ ] `EX-MASSFRAC` 基准是"固体中剩余湿分质量分数"，确认与"除去 99.9% 水"等目标一致（§3）。
