> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 烘焙工艺答疑搜索验收

职校烘焙教研组用它处理工艺问题相关性标注，取得低覆盖切片阻断的搜索发布结论。按判定快照组装对照评测，以可持续的宏平均和薄弱切片检查阻断回归。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m lesson_judge.cli assess-search --summary
docker compose exec -T app python -m lesson_judge.cli assess-search --case exception --summary
docker compose exec -T app python -m lesson_judge.cli inspect question_judgments
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18266/docs`


调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

[业务规格](docs/SPEC.md)
