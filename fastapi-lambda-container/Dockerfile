# 使用 AWS Lambda Python 3.11 基礎映像
FROM public.ecr.aws/lambda/python:3.11

# 複製 requirements.txt 並安裝依賴
COPY requirements.txt ${LAMBDA_TASK_ROOT}
RUN pip install -r requirements.txt --no-cache-dir

# 複製應用程式代碼
COPY main.py ${LAMBDA_TASK_ROOT}

# 設置 Lambda 處理函數
CMD ["main.handler"]