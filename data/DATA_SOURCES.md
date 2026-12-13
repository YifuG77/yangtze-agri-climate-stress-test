# 数据来源与计量口径

江苏、浙江、安徽、江西、湖北、湖南、四川和重庆均取省级行政区全域。原始统计表、逐日气象和全球格点文件不随仓库分发。模型使用以下四份加工后的输入。

| 来源 | 时间与覆盖 | 变量与处理 | 使用限制 |
|---|---|---|---|
| [国家统计局历年《中国统计年鉴》](https://www.stats.gov.cn/sj/ndsj/index.html) | 数据年 2000–2023，八省市 | [面板](panel.csv)中的 `affected_rate` 为农作物受灾面积除以总播种面积，保留次年出版的年鉴口径 | 修订与灾种分组存在跨期差异。2000 年前受灾率留空，受灾率不等于减产率。 |
| [2024 年鉴表 12-3](https://www.stats.gov.cn/sj/ndsj/2024/html/C12-03.jpg) | 2023 年农牧渔现价产值 | [账簿](portfolio.csv)中 90% 贷款与全部保额按三部门产值联合归一，其余农化贷款按各省农业产值分配 | 产值仅用于设置仿真权重。缺少真实借款人、位置、赔案和保单条款。 |
| [ERA5](https://doi.org/10.24381/cds.adbb2d47) 经 [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) | 1981–2023，16 个格点 | UTC 日最高气温和日降水，按 4–10 月逐点计算[季节指数](panel.csv)，同省两点等权平均 | 取每省最先齐备的两点。点位覆盖有限，日界及地形差异会影响极值。 |
| [CMIP6 HighResMIP 经 Open-Meteo](https://open-meteo.com/en/docs/climate-api) | 1985–2014 与 2030–2049，每省一个匹配点 | MRI-AGCM3-2-S、EC-Earth3P-HR、FGOALS-f3-H 三模式的地区变化取中位数，汇入[校准参数](calibration.json) | 关闭接口的 ERA5-Land 偏差修正。按情景温升缩放地区变化属于研究假设。 |
| [IIASA / NGFS Phase V v5.1](https://doi.org/10.5281/zenodo.17901363) | 2025–2050，每五年一个节点 | [情景输入](paths.csv)取 REMIND-MAgPIE 3.3-4.8 的中国模型区碳价与无损害 GDP、全球温升中位数 | 2025 年为共同情景锚点。模型区和行政区范围有别。未采用 [NGFS 标识的受撤稿影响的损失序列](https://www.ngfs.net/ngfs-scenarios-portal/data-resources/)。 |

## 受灾率与气候响应

`rx5day` 和 `rx30day` 分别为连续五天、三十天的最大降水总量，单位毫米。日降水低于 1 毫米记为干日，`cdd` 和 `cdd_jja` 分别取全季、6–8 月最大连续干日数。
`tx90p` 为日最高温超过该日历日五天窗口第 90 百分位的日数占比，单位为百分数。`hotdry` 统计同时为干日的超温日数。
阈值及各省指数的均值和标准差固定在 1981–1999 年。三个指标组分别取两个标准分的平均值。

`rx5_change` 与 `cdd_change` 是未来期与历史期年度极值第 90 百分位之比。五日降水变化同时作用于三十日降水，连续干日变化同时作用于夏季。
`tx_change` 是季内日最高气温均值之差，单位为 ℃。将 1981–2019 年各点逐日最高温上移 1℃ 后，分别计算 `tx90p_per_degree` 与 `hotdry_per_degree`，单位是百分点和天。
将各情景相对 2025 年现行政策的温升增量除以现行政策 2025–2050 年的温升差，作为地区响应的缩放倍数。

## 金融参数与复核范围

账簿金额为人民币百万元。`ead_m`、`sum_insured_m`、`premium_m` 分别表示贷款违约风险暴露、保险保额和保费。
`pd0` 与 `lgd` 分别为基础违约概率和违约损失率。`physical_logodds` 作用于受灾率超过 10% 的部分，`carbon_logodds_100` 对应碳价每变化 100 个 2010 年美元/吨二氧化碳。
`gdp_gap_pct` 为同年相对现行政策的 GDP 差异，单位是百分点。`lr0` 与 `lr_slope` 分别设定基础赔付率和物理冲击斜率。

[复核脚本](../src/verify.py)重新估计已选回归、年度区块重抽和广义帕累托尾部，重算 2050 年三条路径及相应压力结果。
报告中的四站 GHCN-Daily 对照、逐时 ERA5 核验、2024 年追加检验与跨模式敏感性仅保留在[主报告](../reports/Yangtze_Climate_Risk_IB_CN.pdf)和[方法说明](../reports/Methods_and_Validation.pdf)。

数据沿用各提供方的使用条件，包括 [NGFS 数据条款](https://data.ece.iiasa.ac.at/ngfs/#/license)。Open-Meteo 气象资料经季节汇总和区域加工，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名。

Contains modified Copernicus Climate Change Service information. Neither the European Commission nor ECMWF is responsible for any use of this information.
