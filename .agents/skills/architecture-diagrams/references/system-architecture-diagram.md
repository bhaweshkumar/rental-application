# System Architecture Diagram

## System Architecture Diagram

```plantuml
@startuml
package "Client Layer" {
  [Web App] as Web
  [Mobile App] as Mobile
  [CLI Tool] as CLI
}

package "API Gateway Layer" {
  [API Gateway\nRate Limiting\nAuthentication] as Gateway
}

package "Service Layer" {
  [Auth Service] as Auth
  [User Service] as User
  [Order Service] as Order
  [Payment Service] as Payment
  [Notification Service] as Notification
}

package "Data Layer" {
  database "User DB\nPostgreSQL" as UserDB
  database "Order DB\nPostgreSQL" as OrderDB
  database "Redis Cache" as Cache
  queue "Message Queue\nRabbitMQ" as Queue
}

package "External Services" {
  [Stripe API] as Stripe
  [SendGrid] as SendGrid
  cloud "AWS S3" as S3
}

Web --> Gateway
Mobile --> Gateway
CLI --> Gateway

Gateway --> Auth
Gateway --> User
Gateway --> Order
Gateway --> Payment

Auth --> UserDB
User --> UserDB
User --> Cache
Order --> OrderDB
Order --> Queue
Payment --> Stripe
Queue --> Notification
Notification --> SendGrid

Order --> S3
User --> S3
@enduml
```
