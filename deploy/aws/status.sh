#!/bin/bash
# LuciferOS AWS Deployment Status Checker

REGION="eu-north-1"
CLUSTER_NAME="MetatronOS-Cluster"
STACK_NAME="MetatronOS-Stack"

echo "=== LuciferOS Deployment Status ==="
echo "Region: $REGION"
echo "Stack: $STACK_NAME"
echo "Cluster: $CLUSTER_NAME"
echo

# Check CloudFormation stack status
echo "CloudFormation Stack Status:"
aws cloudformation describe-stacks --stack-name $STACK_NAME --query 'Stacks[0].StackStatus' --output text --region $REGION 2>/dev/null || echo "Stack not found"

# Check ECS cluster
echo
echo "ECS Cluster Status:"
aws ecs describe-clusters --clusters $CLUSTER_NAME --query 'clusters[0].status' --output text --region $REGION 2>/dev/null || echo "Cluster not found"

# Check services
echo
echo "ECS Services Status:"
SERVICES=$(aws ecs list-services --cluster $CLUSTER_NAME --query 'serviceArns[*]' --output text --region $REGION 2>/dev/null)
if [ -n "$SERVICES" ]; then
    for service in $SERVICES; do
        SERVICE_NAME=$(echo $service | awk -F'/' '{print $NF}' | awk -F'-' '{print $1"-"$2}')
        STATUS=$(aws ecs describe-services --cluster $CLUSTER_NAME --services $SERVICE_NAME --query 'services[0].status' --output text --region $REGION 2>/dev/null)
        RUNNING=$(aws ecs describe-services --cluster $CLUSTER_NAME --services $SERVICE_NAME --query 'services[0].runningCount' --output text --region $REGION 2>/dev/null)
        DESIRED=$(aws ecs describe-services --cluster $CLUSTER_NAME --services $SERVICE_NAME --query 'services[0].desiredCount' --output text --region $REGION 2>/dev/null)
        echo "  $SERVICE_NAME: Status=$STATUS, Running=$RUNNING/$DESIRED"
    done
else
    echo "No services found"
fi

# Check recent logs
echo
echo "Recent Application Logs (last 10 lines):"
aws logs tail /ecs/MetatronOS --region $REGION --lines 10 2>/dev/null || echo "No logs available"

echo
echo "=== End Status Check ==="