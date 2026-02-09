# LuciferOS AWS Deployment Guide

This guide provides automated deployment of LuciferOS (Metatron OS) to Amazon ECS using Fargate in the eu-north-1 (Stockholm) region.

## Prerequisites

1. **AWS CLI**: Install and configure AWS CLI
   ```bash
   pip install awscli
   aws configure
   # Enter your AWS credentials and set region to eu-north-1
   ```

2. **Docker**: Install Docker locally for building images

3. **Permissions**: Ensure your AWS user has the following permissions:
   - CloudFormation: Create/Update/Delete stacks
   - ECS: Create clusters, services, task definitions
   - ECR: Create repositories, push images
   - EC2: Create VPC, subnets, security groups
   - IAM: Create roles and policies
   - Logs: Create log groups

## Quick Deployment

1. **Clone and navigate to the repository**:
   ```bash
   cd /workspaces/LuciferOS
   ```

2. **Run the automated deployment script**:
   ```bash
   ./deploy/aws/deploy.sh
   ```

   This script will:
   - Create ECR repositories
   - Build and push Docker images
   - Set up VPC, subnets, and security groups (if needed)
   - Deploy CloudFormation stack with all services
   - Generate secure random passwords

3. **Save the generated credentials** (displayed at the end):
   - API Key
   - Redis Password

## Architecture

The deployment creates:

- **ECS Cluster**: `MetatronOS-Cluster`
- **Services**:
  - `Redis-Service`: Redis database
  - `Elasticsearch-Service`: Log indexing and search
  - `Vault-Service`: Secrets management
  - `DigOneAPI-Service`: Main application API
- **Networking**: VPC with public/private subnets
- **Security**: Security groups with minimal required access
- **Monitoring**: CloudWatch logs for all services

## Accessing the Application

After deployment:

1. **Get the public IP/ALB DNS**:
   ```bash
   aws ecs describe-services --cluster MetatronOS-Cluster --services DigOneAPI-Service --query 'services[0].taskDefinition' --region eu-north-1
   ```

2. **Access the web interface**:
   - URL: `http://<public-ip>:5000`
   - API Status: `http://<public-ip>:5000/status`

## Management Commands

### Check Service Status
```bash
aws ecs describe-services --cluster MetatronOS-Cluster --services DigOneAPI-Service --region eu-north-1
```

### View Logs
```bash
aws logs tail /ecs/MetatronOS --region eu-north-1 --follow
```

### Scale Services
```bash
# Scale API service to 2 instances
aws ecs update-service --cluster MetatronOS-Cluster --service DigOneAPI-Service --desired-count 2 --region eu-north-1
```

### Update Application
```bash
# Build and push new image
docker build -t luciferos/dig-one-api:latest -f docker/Dockerfile .
docker tag luciferos/dig-one-api:latest 509463546091.dkr.ecr.eu-north-1.amazonaws.com/luciferos/dig-one-api:latest
docker push 509463546091.dkr.ecr.eu-north-1.amazonaws.com/luciferos/dig-one-api:latest

# Force service redeployment
aws ecs update-service --cluster MetatronOS-Cluster --service DigOneAPI-Service --force-new-deployment --region eu-north-1
```

## Security Features Enabled

- **Enforced API Keys**: API access requires valid tokens
- **Seccomp Profiles**: System call restrictions on containers
- **Network Isolation**: Services in private subnets
- **Secrets Management**: Vault integration for secure credential storage
- **Audit Logging**: All actions logged to CloudWatch

## Cost Estimation

- **ECS Fargate**: ~$30-50/month (based on usage)
- **ECR Storage**: ~$1/month
- **CloudWatch Logs**: ~$5-10/month
- **Data Transfer**: Variable based on traffic

## Troubleshooting

### Common Issues

1. **Docker Build Fails**: Ensure Docker is running locally
2. **AWS Permissions**: Check IAM policies for required permissions
3. **VPC Limits**: If you hit VPC/subnet limits, use existing resources
4. **Service Startup**: Check CloudWatch logs for container errors

### Cleanup
To remove all resources:
```bash
aws cloudformation delete-stack --stack-name MetatronOS-Stack --region eu-north-1
```

## Advanced Configuration

For production environments, consider:

- **Load Balancer**: Add ALB for SSL termination and load distribution
- **RDS/Aurora**: Replace containerized Redis with managed database
- **OpenSearch**: Use AWS OpenSearch instead of self-hosted Elasticsearch
- **WAF**: Add Web Application Firewall for additional security
- **Backup**: Configure automated backups for persistent data

## Support

For issues with this deployment:
1. Check AWS CloudFormation stack events
2. Review CloudWatch logs
3. Verify security group rules
4. Ensure VPC/subnet configuration is correct