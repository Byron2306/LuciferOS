#!/bin/bash
set -e

# LuciferOS AWS ECS Deployment Script
# Deploys to eu-north-1 region using CloudFormation

# Configuration
REGION="eu-north-1"
ACCOUNT_ID="509463546091"
RESOURCE_GROUP_ARN="arn:aws:resource-groups:eu-north-1:509463546091:group/MetatronOS/0acb9p9kol3uumvuwrwov513ln"
STACK_NAME="MetatronOS-Stack"
TEMPLATE_FILE="deploy/aws/cloudformation-template.yaml"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Starting LuciferOS deployment to AWS ECS...${NC}"

# Check AWS CLI configuration
if ! aws sts get-caller-identity >/dev/null 2>&1; then
    echo -e "${RED}Error: AWS CLI not configured. Run 'aws configure' first.${NC}"
    exit 1
fi

# Set region
export AWS_DEFAULT_REGION=$REGION

# Create ECR repositories
echo -e "${YELLOW}Creating ECR repositories...${NC}"
aws ecr describe-repositories --repository-names luciferos/dig-one-api >/dev/null 2>&1 || \
    aws ecr create-repository --repository-name luciferos/dig-one-api --region $REGION

# Authenticate Docker to ECR
echo -e "${YELLOW}Authenticating Docker to ECR...${NC}"
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com

# Build and push Docker images
echo -e "${YELLOW}Building and pushing Docker images...${NC}"

# Build dig-one-api
docker build -t luciferos/dig-one-api:latest -f docker/Dockerfile .
docker tag luciferos/dig-one-api:latest $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/luciferos/dig-one-api:latest
docker push $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/luciferos/dig-one-api:latest

echo -e "${GREEN}Docker images pushed successfully.${NC}"

# Get VPC and networking information
echo -e "${YELLOW}Checking VPC configuration...${NC}"

# Try to find default VPC
VPC_ID=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text 2>/dev/null || echo "")

if [ -z "$VPC_ID" ]; then
    echo -e "${YELLOW}No default VPC found. Creating new VPC...${NC}"
    # Create VPC
    VPC_ID=$(aws ec2 create-vpc --cidr-block 10.0.0.0/16 --query 'Vpc.VpcId' --output text)
    aws ec2 create-tags --resources $VPC_ID --tags Key=Name,Value=MetatronOS-VPC Key=aws:resource-groups:group,Value=$RESOURCE_GROUP_ARN

    # Create subnets
    SUBNET1=$(aws ec2 create-subnet --vpc-id $VPC_ID --cidr-block 10.0.1.0/24 --availability-zone eu-north-1a --query 'Subnet.SubnetId' --output text)
    SUBNET2=$(aws ec2 create-subnet --vpc-id $VPC_ID --cidr-block 10.0.2.0/24 --availability-zone eu-north-1b --query 'Subnet.SubnetId' --output text)

    # Create Internet Gateway
    IGW_ID=$(aws ec2 create-internet-gateway --query 'InternetGateway.InternetGatewayId' --output text)
    aws ec2 attach-internet-gateway --vpc-id $VPC_ID --internet-gateway-id $IGW_ID

    # Create route table
    RT_ID=$(aws ec2 create-route-table --vpc-id $VPC_ID --query 'RouteTable.RouteTableId' --output text)
    aws ec2 create-route --route-table-id $RT_ID --destination-cidr-block 0.0.0.0/0 --gateway-id $IGW_ID

    # Associate subnets with route table
    aws ec2 associate-route-table --subnet-id $SUBNET1 --route-table-id $RT_ID
    aws ec2 associate-route-table --subnet-id $SUBNET2 --route-table-id $RT_ID

    SUBNET_IDS="$SUBNET1,$SUBNET2"
else
    echo -e "${GREEN}Using existing default VPC: $VPC_ID${NC}"
    # Get existing subnets
    SUBNET_IDS=$(aws ec2 describe-subnets --filters Name=vpc-id,Values=$VPC_ID Name=state,Values=available --query 'Subnets[0:2].SubnetId' --output text | tr '\t' ',')
fi

# Create security group
echo -e "${YELLOW}Creating security group...${NC}"
SG_ID=$(aws ec2 create-security-group --group-name MetatronOS-SG --description "Security group for MetatronOS" --vpc-id $VPC_ID --query 'GroupId' --output text)

# Add rules
aws ec2 authorize-security-group-ingress --group-id $SG_ID --protocol tcp --port 5000 --cidr 0.0.0.0/0 --description "API access"
aws ec2 authorize-security-group-ingress --group-id $SG_ID --protocol tcp --port 22 --cidr 0.0.0.0/0 --description "SSH access"

# Tag security group
aws ec2 create-tags --resources $SG_ID --tags Key=aws:resource-groups:group,Value=$RESOURCE_GROUP_ARN

# Deploy CloudFormation stack
echo -e "${YELLOW}Deploying CloudFormation stack...${NC}"

# Generate random passwords/keys
REDIS_PASSWORD=$(openssl rand -hex 16)
API_KEY=$(openssl rand -hex 16)

aws cloudformation deploy \
    --template-file $TEMPLATE_FILE \
    --stack-name $STACK_NAME \
    --parameter-overrides \
        VpcId=$VPC_ID \
        SubnetIds=$SUBNET_IDS \
        SecurityGroupId=$SG_ID \
        ResourceGroupArn=$RESOURCE_GROUP_ARN \
        RedisPassword=$REDIS_PASSWORD \
        APIKey=$API_KEY \
    --capabilities CAPABILITY_NAMED_IAM \
    --region $REGION

# Wait for stack creation
echo -e "${YELLOW}Waiting for stack creation to complete...${NC}"
aws cloudformation wait stack-create-complete --stack-name $STACK_NAME --region $REGION

# Get outputs
CLUSTER_NAME=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`ClusterName`].OutputValue' --output text)
SERVICES=$(aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].Outputs[?OutputKey==`ServiceNames`].OutputValue' --output text)

echo -e "${GREEN}Deployment completed successfully!${NC}"
echo -e "${GREEN}================================${NC}"
echo -e "Cluster: ${YELLOW}$CLUSTER_NAME${NC}"
echo -e "Services: ${YELLOW}$SERVICES${NC}"
echo -e "Region: ${YELLOW}$REGION${NC}"
echo -e "VPC: ${YELLOW}$VPC_ID${NC}"
echo -e "Security Group: ${YELLOW}$SG_ID${NC}"
echo -e "${GREEN}================================${NC}"
echo -e "API Key: ${RED}$API_KEY${NC} (save this!)"
echo -e "Redis Password: ${RED}$REDIS_PASSWORD${NC} (save this!)"
echo -e "${GREEN}================================${NC}"
echo -e "To check service status: aws ecs describe-services --cluster $CLUSTER_NAME --services $SERVICES --region $REGION"
echo -e "To view logs: aws logs tail /ecs/MetatronOS --region $REGION --follow"
echo -e "To scale services: aws ecs update-service --cluster $CLUSTER_NAME --service DigOneAPI-Service --desired-count 2 --region $REGION"