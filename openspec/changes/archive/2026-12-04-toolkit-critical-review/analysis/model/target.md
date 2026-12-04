# Target model: Mermaid views

Drawn by the generator's own step (`ToolkitMermaidGenerator`, `rdf_persistence_generation/extensions/mermaid.py`) from `target.yaml`, which `rp-uml2linkml` derived from `target.qea` (D-9): the LinkML-first path exercised on the same model. One diagram per module. Classes the toolkit already defines (reused by IRI) are not generated, so they appear only as link ends.

## target_access

```mermaid
classDiagram
    class Constraint {
        <<root>>
    }
    class EnforcementPoint {
        <<root>>
        +uri enforces
    }
    class Membership {
        <<root>>
        +uri member
    }
    class Role {
        <<root>>
    }
    class ServiceAgent {
        <<root>>
    }
    class Tenant {
        <<root>>
        +uri has_policy
    }
    class User {
        <<root>>
    }
    class Principal
    Membership "1" --> "1" Tenant : organization
    Membership "1" --> "1" Role : role
    ServiceAgent "1" --> "0..1" User : acts_for
    Principal <|-- ServiceAgent
    Principal <|-- User
```

## target_collaboration

```mermaid
classDiagram
    class Selector {
        <<root>>
    }
    class State {
        <<root>>
    }
```

## target_modelling

```mermaid
classDiagram
    class DomainModel {
        <<root>>
    }
    class GeneratedArtefact {
        <<root>>
    }
    class Migration {
        <<root>>
    }
    class ModelDiagram {
        <<root>>
    }
    class ModelModule {
        <<root>>
    }
    class ModelVersion {
        <<root>>
    }
    DomainModel "1" --> "1..*" ModelModule : has_module
    DomainModel "1" --> "*" ModelVersion : has_version
    Migration "1" --> "1" ModelVersion : from_version
    Migration "1" --> "1" ModelVersion : to_version
    ModelDiagram "1" --> "1..*" ModelModule : depicts
    ModelVersion "1" --> "*" GeneratedArtefact : generates
```

## target_observability

```mermaid
classDiagram
    class ChangeEvent {
        <<root>>
    }
    class Entity {
        <<root>>
    }
    class Subscription {
        <<root>>
        +uri filtered_by
        +uri subscriber
    }
    class Trace {
        <<root>>
        +List~uri~ groups
    }
    class Activity
    class Aggregate
    ChangeEvent "1" --> "1" Aggregate : about
    Activity <|-- ChangeEvent
```

## target_resources

```mermaid
classDiagram
    class Aggregate {
        <<root>>
    }
    class NodeShape {
        <<root>>
    }
    class NonRDFSource {
        <<root>>
    }
    class Part {
        <<root>>
    }
    class RDFSource {
        <<root>>
    }
    class Revision {
        <<root>>
    }
    class SearchIndex {
        <<root>>
    }
    class UnitOfWork {
        <<root>>
    }
    class ValidationReport {
        <<root>>
    }
    class View {
        <<root>>
    }
    class WorkHandle {
        <<root>>
    }
    class Entity
    class State
    Aggregate "1" --> "1" NodeShape : conforms_to
    Aggregate "1" --> "*" Part : has_part
    Aggregate "1" --> "1..*" Revision : has_revision
    Aggregate "1" --> "0..1" State : in_state
    RDFSource <|-- Aggregate
    NonRDFSource "1" --> "1" RDFSource : described_by
    RDFSource <|-- Part
    Entity <|-- Revision
    SearchIndex "1" --> "*" RDFSource : indexes
    UnitOfWork "1" --> "1..*" Aggregate : changes
    UnitOfWork "1" --> "0..1" ValidationReport : reports
    View "1" --> "1..*" Aggregate : frames
    WorkHandle "1" --> "1" UnitOfWork : holds
```

## target_surfaces

```mermaid
classDiagram
    class ApiSurface {
    }
    class ClientPackage {
        <<root>>
    }
    class Deployment {
        <<root>>
    }
    class DocPage {
        <<root>>
    }
    class GraphQLSurface {
        <<root>>
    }
    class McpSurface {
        <<root>>
    }
    class McpTool {
        <<root>>
    }
    class Operation {
        <<root>>
    }
    class RestSurface {
        <<root>>
    }
    class SparqlSurface {
        <<root>>
    }
    class ToolGroup {
        <<root>>
    }
    class UiSchema {
        <<root>>
    }
    class EnforcementPoint
    class GeneratedArtefact
    class ModelVersion
    class Tenant
    class UnitOfWork
    class View
    ApiSurface "1" --> "1" EnforcementPoint : enforced_by
    ApiSurface "1" --> "1..*" Operation : exposes
    ClientPackage "1" --> "1..*" ApiSurface : calls
    GeneratedArtefact <|-- ClientPackage
    Deployment "1" --> "*" Tenant : hosts
    Deployment "1" --> "1..*" ApiSurface : runs
    Deployment "1" --> "1" ModelVersion : serves
    DocPage "1" --> "*" GeneratedArtefact : documents
    ApiSurface <|-- GraphQLSurface
    ApiSurface <|-- McpSurface
    McpTool "1" --> "1" ToolGroup : in_group
    Operation <|-- McpTool
    Operation "1" --> "0..1" UnitOfWork : opens
    Operation "1" --> "*" View : reads
    ApiSurface <|-- RestSurface
    ApiSurface <|-- SparqlSurface
    GeneratedArtefact <|-- UiSchema
```
