# Deployment Diagram

## Deployment Diagram

```plantuml
@startuml
cloud "AWS Cloud" {
  node "VPC" {
    node "Public Subnet" {
      [Application Load Balancer] as ALB
      [NAT Gateway] as NAT
    }

    node "Private Subnet 1" {
      [ECS Container\nService Instance 1] as ECS1
      [ECS Container\nService Instance 2] as ECS2
    }

    node "Private Subnet 2" {
      database "RDS Primary" as RDS1
      database "RDS Replica" as RDS2
    }

    node "Private Subnet 3" {
      database "ElastiCache\nRedis Cluster" as ElastiCache
    }
  }

  [Route 53\nDNS] as Route53
  [CloudFront CDN] as CloudFront
  [S3 Bucket\nStatic Assets] as S3
  [ECR\nContainer Registry] as ECR
}

actor Users

Users --> Route53
Route53 --> CloudFront
CloudFront --> ALB
CloudFront --> S3

ALB --> ECS1
ALB --> ECS2

ECS1 --> RDS1
ECS2 --> RDS1
RDS1 --> RDS2 : replication

ECS1 --> ElastiCache
ECS2 --> ElastiCache

ECS1 --> S3
ECS2 --> S3

ECS1 ..> ECR : pulls images
ECS2 ..> ECR : pulls images
@enduml
```
