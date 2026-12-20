# C4 Context Diagram

## C4 Context Diagram

    ```plantuml
    @startuml
    !include <C4/C4_Context>

    Person(Customer, "Customer", "Browses and purchases products")
    Person(Admin, "Administrator", "Manages products and orders")

    System(System, "E-Commerce Platform", "Manages products, orders, and customer accounts")

    System_Ext(Email, "Email System", "SendGrid")
    System_Ext(Payment, "Payment Provider", "Stripe")
    System_Ext(Analytics, "Analytics Platform", "Google Analytics")

    Rel(Customer, System, "Browses, orders")
    Rel(Admin, System, "Manages")
    Rel(System, Email, "Sends emails")
    Rel(System, Payment, "Processes payments")
    Rel(System, Analytics, "Tracks events")

    SHOW_LEGEND()
    @enduml
```
