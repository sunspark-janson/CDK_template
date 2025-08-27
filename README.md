# FastAPI Lambda Container with RDS Proxy CDK Template

一個完整的 AWS CDK 模板，實現 FastAPI + Lambda Container + RDS Proxy + PostgreSQL 的現代 Serverless 架構。

## 🏗️ 架構概覽

```
HTTP API Gateway → Lambda Container → RDS Proxy → PostgreSQL
                        |
                   VPC (3-layer)
```

### 核心組件

- **API Gateway HTTP API**: 現代化 API 端點
- **AWS Lambda Container**: 基於 FastAPI 的容器化應用
- **RDS Proxy**: 資料庫連線池管理
- **PostgreSQL RDS**: 高可用資料庫
- **VPC**: 三層網路架構 (Public/Private/Isolated)

## 🚀 快速開始

### 前置需求

- AWS CLI v2+ 已配置
- Node.js 18+
- AWS CDK 2.x
- Docker Desktop
- Python 3.11+

### 部署步驟

1. **克隆並安裝依賴**
   ```bash
   git clone https://github.com/sunspark-janson/CDK_template.git
   cd CDK_template
   npm install
   ```

2. **CDK Bootstrap**
   ```bash
   cdk bootstrap --region ap-southeast-1
   ```

3. **創建 RDS Service-Linked Role** (首次在該地區使用 RDS)
   ```bash
   aws iam create-service-linked-role --aws-service-name rds.amazonaws.com
   ```

4. **部署**
   ```bash
   cdk deploy --require-approval never
   ```

## 📊 API 端點

部署完成後，你將獲得以下 API 端點：

- `GET /` - Hello World
- `GET /health` - 健康檢查 (含資料庫連線)
- `GET /info` - 環境資訊
- `GET /db/test` - 資料庫連線測試
- `POST /db/init` - 初始化資料庫表格
- `GET /users` - 獲取用戶列表
- `POST /users` - 創建新用戶

### 測試範例

```bash
# 健康檢查
curl https://YOUR_API_URL/health

# 創建用戶
curl -X POST https://YOUR_API_URL/users \
  -H "Content-Type: application/json" \
  -d '{"name": "Test User", "email": "test@example.com"}'
```

## 🔧 技術特色

### Lambda 容器配置

- **基礎映像**: AWS Lambda Python 3.11
- **架構**: ARM64 (成本最佳化)
- **記憶體**: 1024MB
- **超時**: 30秒
- **冷啟動**: ~1.5-1.8秒

### 安全實施

- ✅ VPC 三層隔離 (Public → Private → Isolated)
- ✅ Secrets Manager 管理資料庫憑證
- ✅ 強制 TLS 加密連線
- ✅ IAM 最小權限原則
- ✅ 安全群組精確控制

### 性能優化

- ✅ RDS Proxy 連線池管理
- ✅ ARM64 架構降低成本
- ✅ 容器映像優化
- ✅ 資料庫參數調優

## 📁 項目結構

```
├── bin/
│   └── cdk-fastapi-lambda.ts          # CDK App 入口
├── lib/
│   └── cdk-fastapi-lambda-stack.ts    # 主要 CDK Stack 定義
├── fastapi-lambda-container/
│   ├── main.py                        # FastAPI 應用程式
│   ├── requirements.txt               # Python 依賴
│   └── Dockerfile                     # Lambda 容器配置
├── FastAPI-Lambda-RDS-Implementation-Plan.md  # 完整實施文檔
└── README.md                          # 本文檔
```

## 🚨 已知問題與解決方案

### 1. RDS Service-Linked Role 錯誤
**問題**: "The service-linked role for RDS does not exist"  
**解決**: `aws iam create-service-linked-role --aws-service-name rds.amazonaws.com`

### 2. TLS 連線要求
**問題**: "This RDS Proxy requires TLS connections"  
**解決**: 已在 asyncpg 配置中添加 `ssl='require'`

### 3. 冷啟動時間
**現況**: 1.5-1.8 秒  
**改善**: 考慮 Provisioned Concurrency

## 📈 性能指標

**實測數據** (ap-southeast-1 地區):

- **冷啟動**: 1.5-1.8秒
- **熱啟動**: 200-566ms
- **記憶體使用**: 119-143MB / 1024MB (14%)
- **資料庫查詢**: 200-400ms

## 🎯 生產環境建議

### 短期改進
- [ ] 實施 Provisioned Concurrency
- [ ] 添加 CloudWatch Alarms
- [ ] 實施 API 認證和速率限制

### 中期改進
- [ ] 升級到 Multi-AZ 部署
- [ ] 實施 WAF 保護
- [ ] 建立災難恢復計劃

### 長期改進
- [ ] 微服務架構拆分
- [ ] 多地區部署
- [ ] Aurora Serverless v2

## 💡 技術洞察

**關鍵設計決策**:
- **Secrets Manager vs IAM 認證**: 選擇穩定性勝過複雜性
- **容器 vs ZIP 包**: 靈活依賴管理的重要性
- **三層 VPC**: 安全隔離的最佳實踐

**學習重點**:
- Lambda 容器冷啟動時間權衡
- RDS Proxy 在高併發場景的價值
- CDK 基礎設施即代碼的強大功能

## 📚 相關資源

- [完整實施文檔](./FastAPI-Lambda-RDS-Implementation-Plan.md)
- [AWS CDK 官方文檔](https://docs.aws.amazon.com/cdk/)
- [FastAPI 官方文檔](https://fastapi.tiangolo.com/)
- [AWS Lambda 容器映像](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html)

## 🤝 貢獻

歡迎 Issue 和 Pull Request！

## 📄 授權

MIT License - 詳見 LICENSE 文件

---

**Made with ❤️ for modern serverless applications**

## Useful CDK commands

* `npm run build`   compile typescript to js
* `npm run watch`   watch for changes and compile
* `npm run test`    perform the jest unit tests
* `npx cdk deploy`  deploy this stack to your default AWS account/region
* `npx cdk diff`    compare deployed stack with current state
* `npx cdk synth`   emits the synthesized CloudFormation template
