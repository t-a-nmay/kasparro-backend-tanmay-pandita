# Cloud Deployment Guide

This guide covers deploying the Kasparro ETL system to AWS, GCP, and Azure.

## AWS Deployment

### Prerequisites
- AWS CLI configured
- Docker installed
- AWS account with appropriate permissions

### Step 1: Setup RDS PostgreSQL

```bash
# Create RDS instance
aws rds create-db-instance \
    --db-instance-identifier kasparro-db \
    --db-instance-class db.t3.micro \
    --engine postgres \
    --master-username postgres \
    --master-user-password YOUR_PASSWORD \
    --allocated-storage 20

# Get endpoint
aws rds describe-db-instances \
    --db-instance-identifier kasparro-db \
    --query 'DBInstances[0].Endpoint.Address'
```

### Step 2: Push to ECR

```bash
# Create ECR repository
aws ecr create-repository --repository-name kasparro-etl

# Login to ECR
aws ecr get-login-password --region us-east-1 | \
    docker login --username AWS --password-stdin \
    YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com

# Build and push
docker build -t kasparro-etl .
docker tag kasparro-etl:latest \
    YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/kasparro-etl:latest
docker push YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/kasparro-etl:latest
```

### Step 3: Deploy to ECS

```bash
# Create ECS cluster
aws ecs create-cluster --cluster-name kasparro-cluster

# Create task definition (see task-definition.json below)
aws ecs register-task-definition --cli-input-json file://task-definition.json

# Create service
aws ecs create-service \
    --cluster kasparro-cluster \
    --service-name kasparro-service \
    --task-definition kasparro-task \
    --desired-count 1 \
    --launch-type FARGATE \
    --network-configuration "awsvpcConfiguration={subnets=[subnet-xxx],securityGroups=[sg-xxx],assignPublicIp=ENABLED}"
```

### Step 4: Setup Scheduled ETL (EventBridge)

```bash
# Create EventBridge rule for hourly ETL
aws events put-rule \
    --name kasparro-etl-hourly \
    --schedule-expression "rate(1 hour)"

# Add ECS task as target
aws events put-targets \
    --rule kasparro-etl-hourly \
    --targets "Id"="1","Arn"="arn:aws:ecs:us-east-1:ACCOUNT:cluster/kasparro-cluster","RoleArn"="arn:aws:iam::ACCOUNT:role/ecsEventsRole","EcsParameters"="{TaskDefinitionArn=arn:aws:ecs:us-east-1:ACCOUNT:task-definition/kasparro-task,TaskCount=1,LaunchType=FARGATE}"
```

### Step 5: Configure CloudWatch Logs

Logs are automatically sent to CloudWatch Logs group: `/ecs/kasparro-task`

```bash
# View logs
aws logs tail /ecs/kasparro-task --follow
```

### Task Definition (task-definition.json)

```json
{
  "family": "kasparro-task",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "containerDefinitions": [
    {
      "name": "kasparro-app",
      "image": "YOUR_ACCOUNT.dkr.ecr.us-east-1.amazonaws.com/kasparro-etl:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {"name": "POSTGRES_HOST", "value": "your-rds-endpoint.rds.amazonaws.com"},
        {"name": "POSTGRES_USER", "value": "postgres"},
        {"name": "POSTGRES_PASSWORD", "value": "YOUR_PASSWORD"},
        {"name": "POSTGRES_DB", "value": "kasparro_db"},
        {"name": "API_KEY", "value": "YOUR_API_KEY"}
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/kasparro-task",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

---

## GCP Deployment

### Prerequisites
- gcloud CLI configured
- Docker installed
- GCP project created

### Step 1: Setup Cloud SQL PostgreSQL

```bash
# Create Cloud SQL instance
gcloud sql instances create kasparro-db \
    --database-version=POSTGRES_14 \
    --tier=db-f1-micro \
    --region=us-central1

# Create database
gcloud sql databases create kasparro_db --instance=kasparro-db

# Set password
gcloud sql users set-password postgres \
    --instance=kasparro-db \
    --password=YOUR_PASSWORD
```

### Step 2: Push to Container Registry

```bash
# Configure Docker
gcloud auth configure-docker

# Build and push
docker build -t gcr.io/YOUR_PROJECT/kasparro-etl .
docker push gcr.io/YOUR_PROJECT/kasparro-etl
```

### Step 3: Deploy to Cloud Run

```bash
# Deploy
gcloud run deploy kasparro-api \
    --image gcr.io/YOUR_PROJECT/kasparro-etl \
    --platform managed \
    --region us-central1 \
    --add-cloudsql-instances YOUR_PROJECT:us-central1:kasparro-db \
    --set-env-vars POSTGRES_HOST=/cloudsql/YOUR_PROJECT:us-central1:kasparro-db \
    --set-env-vars POSTGRES_USER=postgres \
    --set-env-vars POSTGRES_PASSWORD=YOUR_PASSWORD \
    --set-env-vars API_KEY=YOUR_API_KEY \
    --allow-unauthenticated
```

### Step 4: Setup Scheduled ETL (Cloud Scheduler)

```bash
# Create Cloud Scheduler job
gcloud scheduler jobs create http kasparro-etl-hourly \
    --schedule="0 * * * *" \
    --uri="https://YOUR_CLOUD_RUN_URL/trigger-etl" \
    --http-method=POST \
    --location=us-central1
```

### Step 5: View Logs

```bash
# View logs in Cloud Logging
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=kasparro-api" --limit 50
```

---

## Azure Deployment

### Prerequisites
- Azure CLI configured
- Docker installed
- Azure subscription

### Step 1: Setup Azure Database for PostgreSQL

```bash
# Create resource group
az group create --name kasparro-rg --location eastus

# Create PostgreSQL server
az postgres server create \
    --resource-group kasparro-rg \
    --name kasparro-db \
    --location eastus \
    --admin-user postgres \
    --admin-password YOUR_PASSWORD \
    --sku-name B_Gen5_1

# Create database
az postgres db create \
    --resource-group kasparro-rg \
    --server-name kasparro-db \
    --name kasparro_db
```

### Step 2: Push to Azure Container Registry

```bash
# Create ACR
az acr create \
    --resource-group kasparro-rg \
    --name kasparroregistry \
    --sku Basic

# Login
az acr login --name kasparroregistry

# Build and push
docker build -t kasparroregistry.azurecr.io/kasparro-etl .
docker push kasparroregistry.azurecr.io/kasparro-etl
```

### Step 3: Deploy to Azure Container Instances

```bash
# Deploy
az container create \
    --resource-group kasparro-rg \
    --name kasparro-app \
    --image kasparroregistry.azurecr.io/kasparro-etl \
    --dns-name-label kasparro-app \
    --ports 8000 \
    --environment-variables \
        POSTGRES_HOST=kasparro-db.postgres.database.azure.com \
        POSTGRES_USER=postgres@kasparro-db \
        POSTGRES_PASSWORD=YOUR_PASSWORD \
        API_KEY=YOUR_API_KEY
```

### Step 4: Setup Scheduled ETL (Logic Apps)

1. Create Logic App in Azure Portal
2. Use "Recurrence" trigger (every hour)
3. Add HTTP action to call ETL endpoint
4. Configure authentication

### Step 5: View Logs

```bash
# View container logs
az container logs \
    --resource-group kasparro-rg \
    --name kasparro-app \
    --follow
```

---

## Verification Checklist

After deployment, verify:

- [ ] API health endpoint responds: `curl https://your-url/health`
- [ ] Database connection successful
- [ ] ETL runs successfully (check logs)
- [ ] Scheduled job is active
- [ ] Data appears in database
- [ ] API endpoints return data
- [ ] Logs are accessible in cloud console
- [ ] Metrics are being collected

## Monitoring Setup

### CloudWatch (AWS)
```bash
# Create dashboard
aws cloudwatch put-dashboard \
    --dashboard-name kasparro-dashboard \
    --dashboard-body file://dashboard.json
```

### Cloud Monitoring (GCP)
```bash
# Create alert policy
gcloud alpha monitoring policies create \
    --notification-channels=CHANNEL_ID \
    --display-name="Kasparro ETL Failures" \
    --condition-display-name="ETL Error Rate" \
    --condition-threshold-value=1 \
    --condition-threshold-duration=300s
```

### Azure Monitor (Azure)
Create alerts in Azure Portal for:
- Container restart events
- High error rates
- Database connection failures

---

## Cost Optimization

### AWS
- Use Fargate Spot for non-critical workloads
- Schedule ECS tasks only when needed
- Use RDS Aurora Serverless for variable workloads

### GCP
- Use Cloud Run (pay per request)
- Configure max instances
- Use Cloud SQL with automatic storage increase

### Azure
- Use Azure Container Instances (pay per second)
- Configure auto-shutdown for dev environments
- Use Azure Database for PostgreSQL flexible server

---

## Rollback Procedure

### AWS
```bash
# Rollback to previous task definition
aws ecs update-service \
    --cluster kasparro-cluster \
    --service kasparro-service \
    --task-definition kasparro-task:PREVIOUS_REVISION
```

### GCP
```bash
# Deploy previous revision
gcloud run services update-traffic kasparro-api \
    --to-revisions=PREVIOUS_REVISION=100
```

### Azure
```bash
# Restart with previous image
az container create ... --image kasparroregistry.azurecr.io/kasparro-etl:PREVIOUS_TAG
```

---

## Troubleshooting

### Database Connection Issues
1. Check security groups/firewall rules
2. Verify database credentials
3. Ensure database is publicly accessible (or use VPC)
4. Check SSL requirements

### Container Fails to Start
1. Check environment variables
2. Verify image exists in registry
3. Check container logs
4. Verify resource limits (CPU/memory)

### Scheduled Job Not Running
1. Verify IAM roles/permissions
2. Check scheduler configuration
3. View scheduler logs
4. Test manual trigger