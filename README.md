# 长江流域农业信贷与产险组合气候压力测试

One-year credit losses and insurance claims under three climate scenarios in eight Yangtze provinces and municipalities.

[研究报告](reports/Yangtze_Climate_Risk_IB_CN.pdf) · [方法与验证](reports/Methods_and_Validation.pdf) · [已执行的 Notebook](notebooks/Yangtze_Risk.ipynb)

研究用八省市 2000–2023 年的 192 个省年重建农作物受灾率，
测算 80 亿元贷款与 20 亿元农险保额在三条气候路径下的一年期损失。
模型以 ERA5 气象指标拟合受灾率，
结合 CMIP6 区域变化与 NGFS 第五阶段情景模拟信用损失和毛赔款。
2050 年现行政策下，组合 99% CVaR 为 4.20 亿元，
强降水与干热指标各上调 30% 时，资本代理增加 3,012 万元。
2020–2023 年留出期内，
气象模型的平均绝对误差低于近五年均值基准，高于省份加趋势基准。

## 核心结果

| 指标 | 测算结果 | 基准或对照 | 复核表 |
|---|---:|---|---|
| 受灾率 MAE，2020–2023 年 | 3.91 个百分点 | 趋势 3.62，近五年均值 5.40 | [逐省留出预测](results/holdout.csv) |
| 2050 年现行政策 99% CVaR | 420.3 百万元 | 延迟转型 444.9，净零 479.6 百万元 | [情景损失](results/scenarios.csv) |
| 净零与现行政策平均损失持平 | 基准传导系数的 35.1% | 基准下净零多损失 1,418 万元 | [反向压力](results/boundary.csv) |
| 强降水与干热各上调 30% | 资本代理增加 3,012 万元 | 比两个单项之和多 405 万元 | [联合压力](results/overlays.csv) |
| 天气指数合约盈亏平衡年费 | 1,204 万元 | 报价 1,304 万元，净 CVaR 增加约 99 万元 | [对冲方案](results/mitigation.csv) |

后四行均取 2050 年，联合压力和对冲以现行政策为基准。
99% CVaR 取 40,000 条模拟路径中损失最高的 400 条的平均值，
经济资本代理等于 CVaR 减平均总损失。
表内后缀 `_m` 表示人民币百万元。年费、报价和差额分别按未舍入的模拟值取整。

以[对冲方案](results/mitigation.csv)中的 `weather_index` 行为例，
将情景年费 `annual_cost_m` 加上净尾部损失降幅 `es_saving_m`，
即可得到持平年费。降幅为负表示付费后尾部损失增加。

## 仓库结构

- [reports/](reports/) 收录五页研究报告和三页方法说明。
- [notebooks/](notebooks/) 逐项重算模型误差、情景损失、资本增量与对冲价格。
- [src/model.py](src/model.py) 实现受灾率回归、年度重抽、尾部拟合与组合损失计算。
- [src/verify.py](src/verify.py) 将重算值与 [results/](results/) 的五张审计表比对。
- [data/DATA_SOURCES.md](data/DATA_SOURCES.md) 说明数据来源、变量、计量单位和校准口径。

## 数据来源与复现

[省年面板](data/panel.csv)保存 1981–2023 年季节气象指标与 2000 年以后的受灾率。
[仿真账簿](data/portfolio.csv)列出各省各行业的贷款敞口、保额和金融参数。
[气候参数](data/calibration.json)和[政策路径](data/paths.csv)分别给出地区气候响应与情景输入。

在仓库根目录用 Python 3.13 安装依赖并执行只读复核。

```bash
python -m pip install -r requirements.txt
python src/verify.py
```

脚本按已选规格重估 2000–2019 年的回归系数，复核留出期 32 个省年。
随后重新拟合极值尾部，模拟 2050 年三条路径，
求传导系数持平点并重算联合压力与对冲方案。
Notebook 可单独在 Python 内核中顺序运行，第三节允许调整两项压力幅度。
公开版从加工后的省年数据起算，
省略原始数据采集、逐日指数构造、候选模型筛选和报告排版步骤。

## 方法边界与说明

- 同季气象用于灾后重建。2020 年洪涝期间，
  模型在江西、湖北分别低估受灾率 10.0 和 9.3 个百分点。
- 100 亿元是贷款违约风险暴露与农险保额的名义规模之和。
  信用与赔付参数为仿真假设，合约报价按预期赔付的 1.2 倍计算。
- 联合上调 30% 是额外压力假设，四站观测不能据此推断全流域的气候偏差。
- 报告讨论的 HDMR 与 DREAM(ZS) 未用于本次受灾率估计或金融参数校准。
