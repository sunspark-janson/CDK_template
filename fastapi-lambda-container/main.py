from fastapi import FastAPI, HTTPException
from mangum import Mangum
import json
import os
import asyncio
import asyncpg
import boto3
from botocore.exceptions import ClientError
from typing import List, Dict, Any

# 創建 FastAPI 應用實例
app = FastAPI(
    title="FastAPI Lambda Container with RDS",
    description="A FastAPI application running on AWS Lambda via container with PostgreSQL RDS Proxy",
    version="2.0.0"
)

# 全域資料庫連線池
db_pool = None

async def get_secret(secret_arn: str) -> Dict[str, Any]:
    """從 AWS Secrets Manager 取得資料庫憑證"""
    try:
        session = boto3.session.Session()
        client = session.client(
            service_name='secretsmanager',
            region_name=os.environ.get('AWS_REGION', 'ap-southeast-1')
        )
        get_secret_value_response = client.get_secret_value(SecretId=secret_arn)
        return json.loads(get_secret_value_response['SecretString'])
    except ClientError as e:
        print(f"Error getting secret: {e}")
        raise HTTPException(status_code=500, detail="Database configuration error")

async def get_db_connection():
    """取得資料庫連線池"""
    global db_pool
    
    if db_pool is None:
        # 從環境變數取得配置
        proxy_endpoint = os.environ.get('RDS_PROXY_ENDPOINT')
        db_name = os.environ.get('DB_NAME', 'fastapidb')
        secret_arn = os.environ.get('DB_SECRET_ARN')
        
        if not proxy_endpoint or not secret_arn:
            raise HTTPException(status_code=500, detail="Database configuration missing")
        
        # 取得資料庫憑證
        credentials = await get_secret(secret_arn)
        
        # 建立連線池
        try:
            db_pool = await asyncpg.create_pool(
                host=proxy_endpoint,
                port=5432,
                database=db_name,
                user=credentials['username'],
                password=credentials['password'],
                min_size=1,
                max_size=3,
                command_timeout=30,
                server_settings={
                    'application_name': 'fastapi_lambda',
                },
                ssl='require'  # RDS Proxy requires TLS
            )
            print("Database connection pool created successfully")
        except Exception as e:
            print(f"Error creating database pool: {e}")
            raise HTTPException(status_code=500, detail="Database connection error")
    
    return db_pool

@app.get("/")
def read_root():
    """根路徑 - Hello World"""
    return {
        "message": "Hello from FastAPI on Lambda Container with RDS!",
        "status": "success",
        "environment": "AWS Lambda",
        "runtime": "Container",
        "database": "PostgreSQL via RDS Proxy"
    }

@app.get("/health")
async def health_check():
    """健康檢查端點 - 包含資料庫連線檢查"""
    health_status = {
        "status": "healthy",
        "service": "fastapi-lambda-container",
        "version": "2.0.0",
        "database": "unknown"
    }
    
    try:
        # 嘗試資料庫連線檢查
        pool = await get_db_connection()
        async with pool.acquire() as connection:
            result = await connection.fetchval("SELECT 1")
            if result == 1:
                health_status["database"] = "healthy"
            else:
                health_status["database"] = "unhealthy"
    except Exception as e:
        health_status["database"] = f"error: {str(e)}"
        health_status["status"] = "degraded"
    
    return health_status

@app.get("/info")
def get_info():
    """獲取環境資訊"""
    return {
        "python_version": os.environ.get("PYTHON_VERSION", "unknown"),
        "aws_region": os.environ.get("AWS_REGION", "unknown"),
        "lambda_function_name": os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "unknown"),
        "lambda_memory_size": os.environ.get("AWS_LAMBDA_FUNCTION_MEMORY_SIZE", "unknown"),
        "lambda_runtime": "container",
        "rds_proxy_endpoint": os.environ.get("RDS_PROXY_ENDPOINT", "unknown"),
        "database_name": os.environ.get("DB_NAME", "unknown")
    }

@app.post("/echo")
def echo_request(data: dict):
    """回顯請求數據"""
    return {
        "received": data,
        "message": "Echo from FastAPI Lambda Container with RDS"
    }

@app.get("/db/test")
async def test_database():
    """測試資料庫連線"""
    try:
        pool = await get_db_connection()
        async with pool.acquire() as connection:
            # 測試基本查詢
            result = await connection.fetchval("SELECT version()")
            return {
                "status": "success",
                "message": "Database connection successful",
                "postgres_version": result,
                "connection_info": {
                    "host": os.environ.get("RDS_PROXY_ENDPOINT"),
                    "database": os.environ.get("DB_NAME")
                }
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")

@app.get("/db/init")
async def init_database():
    """初始化資料庫表格（僅用於測試）"""
    try:
        pool = await get_db_connection()
        async with pool.acquire() as connection:
            # 創建測試表格
            await connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                )
            """)
            
            # 插入測試數據
            await connection.execute("""
                INSERT INTO users (name, email) 
                VALUES ('FastAPI Test User', 'test@fastapi.com')
                ON CONFLICT (email) DO NOTHING
            """)
            
            return {
                "status": "success",
                "message": "Database initialized successfully"
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database initialization failed: {str(e)}")

@app.get("/users")
async def get_users():
    """取得所有用戶"""
    try:
        pool = await get_db_connection()
        async with pool.acquire() as connection:
            rows = await connection.fetch("SELECT id, name, email, created_at FROM users ORDER BY id")
            users = []
            for row in rows:
                users.append({
                    "id": row["id"],
                    "name": row["name"],
                    "email": row["email"],
                    "created_at": row["created_at"].isoformat()
                })
            return {
                "status": "success",
                "users": users,
                "count": len(users)
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch users: {str(e)}")

@app.post("/users")
async def create_user(user_data: dict):
    """創建新用戶"""
    try:
        if "name" not in user_data or "email" not in user_data:
            raise HTTPException(status_code=400, detail="Missing required fields: name and email")
        
        pool = await get_db_connection()
        async with pool.acquire() as connection:
            user_id = await connection.fetchval(
                "INSERT INTO users (name, email) VALUES ($1, $2) RETURNING id",
                user_data["name"], user_data["email"]
            )
            
            return {
                "status": "success",
                "message": "User created successfully",
                "user": {
                    "id": user_id,
                    "name": user_data["name"],
                    "email": user_data["email"]
                }
            }
    except Exception as e:
        if "duplicate key value violates unique constraint" in str(e):
            raise HTTPException(status_code=409, detail="Email already exists")
        raise HTTPException(status_code=500, detail=f"Failed to create user: {str(e)}")

# Mangum 適配器 - 將 ASGI 應用包裝為 Lambda 處理函數
handler = Mangum(app, lifespan="off")