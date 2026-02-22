# AWS ECS + ChromaDB + EFS Setup Guide

## 🏗️ Architecture Overview

### Current Issues
- ❌ Both tasks using `PersistentClient` (causes file locking)
- ❌ Concurrent access to EFS from multiple tasks
- ❌ ChromaDB not running as a server
- ❌ Risk of data corruption

### Recommended Architecture

```
┌─────────────────────────────────────────────────┐
│                  AWS ECS Cluster                 │
│                                                  │
│  ┌──────────────────────┐                       │
│  │   ChromaDB Server    │                       │
│  │   (1 Task)           │                       │
│  │                      │                       │
│  │   - Runs HTTP Server │                       │
│  │   - Port 8000        │                       │
│  │   - Writes to EFS    │                       │
│  └──────────┬───────────┘                       │
│             │                                    │
│             │ EFS Mount                          │
│             ▼                                    │
│  ┌─────────────────────┐                        │
│  │    EFS Storage      │                        │
│  │  /data/chromadb     │                        │
│  └─────────────────────┘                        │
│             ▲                                    │
│             │ HTTP (Port 8000)                   │
│             │                                    │
│  ┌──────────┴───────────┐                       │
│  │   AskBridge API      │                       │
│  │   (N Tasks)          │                       │
│  │                      │                       │
│  │   - HTTP Client      │                       │
│  │   - No EFS needed    │                       │
│  │   - Can scale freely │                       │
│  └──────────────────────┘                       │
└─────────────────────────────────────────────────┘
```

## ✅ Benefits of Server Mode

1. **Single Writer**: Only ChromaDB server writes to EFS (no conflicts)
2. **Scalability**: Scale AskBridge independently (no EFS conflicts)
3. **Performance**: HTTP client is faster than shared filesystem
4. **Reliability**: No file locking issues or data corruption
5. **Simpler**: AskBridge tasks don't need EFS mounts

## 📋 Implementation Steps

### Step 1: Create ChromaDB Server Task

**ECS Task Definition (`chromadb-server-task.json`):**

```json
{
  "family": "chromadb-server",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "1024",
  "memory": "2048",
  "containerDefinitions": [
    {
      "name": "chromadb",
      "image": "chromadb/chroma:latest",
      "essential": true,
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp",
          "name": "chromadb"
        }
      ],
      "environment": [
        {
          "name": "IS_PERSISTENT",
          "value": "TRUE"
        },
        {
          "name": "PERSIST_DIRECTORY",
          "value": "/data/chromadb"
        },
        {
          "name": "ANONYMIZED_TELEMETRY",
          "value": "FALSE"
        }
      ],
      "mountPoints": [
        {
          "sourceVolume": "chromadb-efs",
          "containerPath": "/data",
          "readOnly": false
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/chromadb-server",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "chromadb"
        }
      },
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8000/api/v1/heartbeat || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3,
        "startPeriod": 60
      }
    }
  ],
  "volumes": [
    {
      "name": "chromadb-efs",
      "efsVolumeConfiguration": {
        "fileSystemId": "fs-xxxxx",
        "rootDirectory": "/chromadb",
        "transitEncryption": "ENABLED",
        "authorizationConfig": {
          "accessPointId": "fsap-xxxxx",
          "iam": "ENABLED"
        }
      }
    }
  ],
  "executionRoleArn": "arn:aws:iam::xxxxx:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::xxxxx:role/ecsTaskRole"
}
```

### Step 2: Create ECS Service for ChromaDB

```bash
aws ecs create-service \
  --cluster your-cluster-name \
  --service-name chromadb-server \
  --task-definition chromadb-server \
  --desired-count 1 \
  --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={
    subnets=[subnet-xxxxx],
    securityGroups=[sg-xxxxx],
    assignPublicIp=DISABLED
  }" \
  --service-registries "registryArn=arn:aws:servicediscovery:region:account:service/srv-xxxxx"
```

### Step 3: Set Up AWS Cloud Map (Service Discovery)

```bash
# Create namespace
aws servicediscovery create-private-dns-namespace \
  --name sciencebridge.local \
  --vpc vpc-xxxxx

# Create service
aws servicediscovery create-service \
  --name chromadb \
  --dns-config "NamespaceId=ns-xxxxx,DnsRecords=[{Type=A,TTL=60}]" \
  --health-check-custom-config FailureThreshold=1
```

### Step 4: Update AskBridge Task

**ECS Task Definition (`askbridge-task.json`):**

```json
{
  "family": "askbridge-api",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "2048",
  "memory": "4096",
  "containerDefinitions": [
    {
      "name": "askbridge",
      "image": "your-registry/askbridge:latest",
      "essential": true,
      "portMappings": [
        {
          "containerPort": 8001,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "CHROMADB_HOST",
          "value": "chromadb.sciencebridge.local"
        },
        {
          "name": "CHROMADB_PORT",
          "value": "8000"
        },
        {
          "name": "CHROMADB_PATH",
          "value": ""
        }
      ],
      "secrets": [
        {
          "name": "OPENAI_API_KEY",
          "valueFrom": "arn:aws:secretsmanager:region:account:secret:openai-key"
        }
      ]
    }
  ]
}
```

**Note:** No EFS mount needed for AskBridge!

### Step 5: Security Group Configuration

**ChromaDB Security Group:**
```
Inbound Rules:
- Port 8000 (TCP) from AskBridge Security Group
- Allow health checks from ECS service

Outbound Rules:
- All traffic (for pulling images, etc.)
```

**AskBridge Security Group:**
```
Inbound Rules:
- Port 8001 (TCP) from ALB Security Group

Outbound Rules:
- Port 8000 (TCP) to ChromaDB Security Group
- Port 443 (HTTPS) for OpenAI API
- All traffic to VPC endpoints
```

### Step 6: EFS Configuration

**EFS File System:**
```
Performance Mode: General Purpose
Throughput Mode: Bursting (or Provisioned for high load)
Encryption: Enabled
Lifecycle Policy: None (keep all data)
```

**EFS Access Point:**
```json
{
  "AccessPointId": "fsap-xxxxx",
  "RootDirectory": {
    "Path": "/chromadb",
    "CreationInfo": {
      "OwnerUid": 1000,
      "OwnerGid": 1000,
      "Permissions": "755"
    }
  },
  "PosixUser": {
    "Uid": 1000,
    "Gid": 1000
  }
}
```

### Step 7: Environment Variables

**For ChromaDB Task:**
```bash
PERSIST_DIRECTORY=/data/chromadb
IS_PERSISTENT=TRUE
ANONYMIZED_TELEMETRY=FALSE
```

**For AskBridge Task:**
```bash
CHROMADB_HOST=chromadb.sciencebridge.local
CHROMADB_PORT=8000
CHROMADB_PATH=
OPENAI_API_KEY=<from-secrets-manager>
MONGODB_URI=<from-secrets-manager>
```

## 🧪 Testing the Setup

### 1. Verify ChromaDB Server is Running

```bash
# From another ECS task or EC2 in same VPC
curl http://chromadb.sciencebridge.local:8000/api/v1/heartbeat

# Expected response:
# {"nanosecond heartbeat": 1234567890}
```

### 2. Check ChromaDB Collections

```bash
curl http://chromadb.sciencebridge.local:8000/api/v1/collections
```

### 3. Test from AskBridge

Check logs for:
```
✅ HTTP Client mode - suitable for production with ChromaDB server
Using HttpClient for chromadb.sciencebridge.local:8000
ChromaDB client initialized successfully
```

### 4. Verify EFS Mounting

```bash
# SSH into ChromaDB task
df -h | grep /data

# Should show EFS mount:
# fs-xxxxx.efs.us-east-1.amazonaws.com:/ 8.0E     0  8.0E   0% /data
```

## 📊 Scaling Configuration

### ChromaDB Server
```
Desired Count: 1
Minimum Count: 1
Maximum Count: 1
```
⚠️ **Important**: Do NOT scale ChromaDB server beyond 1 task

### AskBridge API
```
Desired Count: 2
Minimum Count: 1
Maximum Count: 10

Auto Scaling:
- Target CPU: 70%
- Target Memory: 80%
- Scale out cooldown: 300s
- Scale in cooldown: 600s
```

## 💰 Cost Optimization

### EFS Costs
```
Standard Storage: $0.30/GB/month
Infrequent Access: $0.025/GB/month (70% cheaper)

Recommendation: Use Lifecycle Policy to move data not accessed for 30 days to IA
```

### Fargate Costs
```
ChromaDB (1 CPU, 2GB RAM): ~$30/month
AskBridge (2 CPU, 4GB RAM) x 2: ~$120/month

Total: ~$150/month + EFS storage
```

## 🔒 Security Best Practices

1. **Use VPC Endpoints** for AWS services (no internet gateway needed)
2. **Enable EFS Encryption** at rest and in transit
3. **Use Secrets Manager** for sensitive environment variables
4. **Implement IAM Roles** with least privilege
5. **Enable CloudWatch Logs** for auditing
6. **Use Security Groups** to restrict traffic

## 🚨 Monitoring & Alerts

### CloudWatch Alarms

**ChromaDB Health:**
```
Metric: HealthCheckStatus
Threshold: < 1
Action: SNS notification + restart task
```

**EFS Throughput:**
```
Metric: BurstCreditBalance
Threshold: < 1000000000 (1GB)
Action: SNS notification (consider provisioned throughput)
```

**AskBridge Errors:**
```
Metric: HTTP 5xx errors
Threshold: > 10 in 5 minutes
Action: SNS notification + scale out
```

## 🐛 Troubleshooting

### Issue: "Connection refused" from AskBridge

**Solution:**
1. Check Security Groups allow port 8000
2. Verify Cloud Map DNS resolution: `nslookup chromadb.sciencebridge.local`
3. Check ChromaDB task is running and healthy

### Issue: "Permission denied" on EFS

**Solution:**
1. Check EFS Access Point UID/GID matches container user
2. Verify IAM role has `elasticfilesystem:ClientMount` permission
3. Check EFS mount target security groups

### Issue: ChromaDB data not persisting

**Solution:**
1. Verify EFS is mounted: `df -h | grep /data`
2. Check `PERSIST_DIRECTORY` environment variable
3. Ensure EFS file system is not full

## 📚 Additional Resources

- [ChromaDB Documentation](https://docs.trychroma.com/)
- [AWS ECS Best Practices](https://docs.aws.amazon.com/AmazonECS/latest/bestpracticesguide/)
- [EFS Performance Tips](https://docs.aws.amazon.com/efs/latest/ug/performance.html)

## 🎯 Summary

### What Changed:
- ✅ ChromaDB runs as HTTP server (single task)
- ✅ AskBridge uses HTTP client (can scale)
- ✅ Only ChromaDB mounts EFS (no conflicts)
- ✅ Service discovery for communication
- ✅ Proper security groups and IAM roles

### Benefits:
- 🚀 No file locking issues
- 🚀 Better performance
- 🚀 Can scale AskBridge freely
- 🚀 Simpler architecture
- 🚀 Production-ready setup

