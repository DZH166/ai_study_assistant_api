# FastAPI 项目启动说明

## 标准启动命令

在一个按 Python 包组织的 FastAPI 项目中，推荐从项目根目录启动服务：

```powershell
python -m uvicorn app.main:app --reload
```

## app.main:app 的含义

其中 `app.main` 对应 `app/main.py`，冒号后的 `app` 对应文件中创建的 `FastAPI` 应用对象。

## 常见启动错误

如果在 `app/` 目录内执行 `python main.py`，项目使用 `from app...` 绝对导入时，可能报 `No module named 'app'`。此时应检查启动目录和启动命令，而不是盲目重装第三方依赖。
