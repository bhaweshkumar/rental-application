# Component Diagram

## Component Diagram

```plantuml
@startuml
package "Frontend" {
  [React UI] as UI
  [Redux Store] as Store
  [React Router] as Router
}

package "API Layer" {
  [REST API] as REST
  [WebSocket] as WS
  [GraphQL] as GQL
}

package "Business Logic" {
  [Product Service] as ProductSvc
  [Order Service] as OrderSvc
  [Auth Service] as AuthSvc
}

package "Data Access" {
  [Product Repository] as ProductRepo
  [Order Repository] as OrderRepo
  [User Repository] as UserRepo
  [Cache Layer] as Cache
}

package "Infrastructure" {
  database "PostgreSQL" as DB
  database "Redis" as Redis
  cloud "AWS S3" as S3
}

UI --> Store
Store --> Router
UI --> REST
UI --> WS
UI --> GQL

REST --> ProductSvc
REST --> OrderSvc
REST --> AuthSvc
WS --> OrderSvc
GQL --> ProductSvc

ProductSvc --> ProductRepo
OrderSvc --> OrderRepo
AuthSvc --> UserRepo

ProductRepo --> DB
OrderRepo --> DB
UserRepo --> DB
ProductRepo --> Cache
Cache --> Redis
ProductSvc --> S3
@enduml
```
