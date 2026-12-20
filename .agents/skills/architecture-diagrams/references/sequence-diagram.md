# Sequence Diagram

## Sequence Diagram

```plantuml
@startuml
actor User
participant "Web App" as Web
participant "API Gateway" as Gateway
participant "Auth Service" as Auth
participant "Order Service" as Order
participant "Payment Service" as Payment
database "Database" as DB
queue "Message Queue" as Queue
participant "Email Service" as Email

User -> Web : Place Order
Web -> Gateway : POST /orders
Gateway -> Auth : Validate Token
Auth --> Gateway : Token Valid

Gateway -> Order : Create Order
Order -> DB : Save Order
DB --> Order : Order Saved
Order -> Payment : Process Payment
Payment -> Payment : Charge Card
Payment --> Order : Payment Success
Order -> Queue : Publish Order Event
Queue -> Email : Send Confirmation
Email -> User : Order Confirmation

Order --> Gateway : Order Created
Gateway --> Web : 201 Created
Web --> User : Order Success

note over User, Email : Async email sent via queue
@enduml
```
