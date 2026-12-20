# Data Flow Diagram

## Data Flow Diagram

```plantuml
@startuml
start
:User Action;
:Frontend App;
if (Validation) then (invalid)
  :Show Error;
  stop
else (valid)
endif
:API Request;
if (Authenticated?) then (no)
  :401 Response;
  stop
else (yes)
endif
:Business Service;
if (Cache) then (hit)
  :Return Cached;
else (miss)
  :Database;
endif
:Transform Data;
:API Response;
:Frontend App;
:Render UI;
stop
@enduml
```
