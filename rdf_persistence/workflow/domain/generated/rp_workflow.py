from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal as _Decimal
from enum import Enum as _Enum
from typing import (
    Any as _Any,
    ClassVar as _ClassVar,
    Literal as _Literal,
    Optional as _Optional,
    Union as _Union
)

from pydantic import (
    BaseModel as _BaseModel,
    ConfigDict as _ConfigDict,
    Field as _Field,
    RootModel as _RootModel,
    SerializationInfo as _SerializationInfo,
    SerializerFunctionWrapHandler as _SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Invalidation
)


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None


class Workflow(ConfiguredBaseModel):
    "The definition of a workflow, read from a file when the service starts and never stored: its name, its states, the state an aggregate starts in and the transitions between states. Its identifier is the IRI of the scheme whose concepts are the states, and it must stay stable once aggregates have states."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    workflow_name: str = _Field(default=..., title="Workflow name", description="The name the workflow goes by, which the workflow annotation of a class refers to.")
    workflow_states: list[str] = _Field(default=..., title="Workflow states", description="The names of the states, lower case, starting with a letter, with digits, hyphens and underscores. The IRI of a state is the workflow\u0027s identifier, a slash and its name.")
    initial_state: str = _Field(default=..., title="Initial state", description="The name of the state a new aggregate starts in, one of the states.")
    workflow_transitions: _Optional[list[WorkflowTransition]] = _Field(default=None, title="Workflow transitions", description="The transitions of the workflow; they are part of its definition.")
    assignable: _Optional[bool] = _Field(default=False, title="Assignable", description="Whether the aggregates under the workflow may have assignees; no by default.")

    @field_validator("workflow_name")
    def pattern_workflow_name(cls, v):
        pattern=re.compile("^[a-z][a-z0-9-]*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid workflow_name format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid workflow_name format: " + str(v)
            raise ValueError(err_msg)
        return v

    @field_validator("workflow_states")
    def pattern_workflow_states(cls, v):
        pattern=re.compile("^[a-z][a-z0-9_-]*$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.fullmatch(element):
                    err_msg = "Invalid workflow_states format: " + str(element)
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.fullmatch(v):
            err_msg = "Invalid workflow_states format: " + str(v)
            raise ValueError(err_msg)
        return v


class WorkflowTransition(ConfiguredBaseModel):
    "One transition of a workflow, from one state to another, with the roles that may make it. The states are named, not given as IRIs."
    from_state: str = _Field(default=..., title="From state", description="The name of the state a transition leaves. A stored record gives an IRI in from_state_iri.")
    to_state: str = _Field(default=..., title="To state", description="The name of the state a transition enters. A stored record gives an IRI in to_state_iri.")
    transition_roles: list[str] = _Field(default=..., title="Transition roles", description="The names of the roles of which one is needed to make the transition.")
    comment_required: _Optional[bool] = _Field(default=False, title="Comment required", description="Whether the transition needs a comment; no by default.")
    clears_assignees: _Optional[bool] = _Field(default=False, title="Clears assignees", description="Whether the transition removes every assignee of the aggregate as it moves it; no by default. Only an edge of an assignable workflow may say yes.")


class UnderWorkflow(ConfiguredBaseModel):
    "A mixin for an aggregate root that follows a workflow, which its class names with the workflow annotation. It gives the root its current state, which only a transition changes, and, under an assignable workflow, its assignees, which only an assignment or a clearing transition changes."
    workflow_status: _Optional[str] = _Field(default=None, title="Workflow status", description="The current state of the aggregate, the IRI of a state of its workflow.")
    assigned_to: _Optional[list[str]] = _Field(default=None, title="Assigned to", description="The principals the aggregate is assigned to, each one who may read it. The toolkit owns the slot: only an assignment or a clearing transition changes it.")


class Transition(Activity):
    "One transition of an aggregate, as an activity: which aggregate it used, from which state to which, when, by whom and with which comment. The toolkit stores it as the activity of the commit that moves the aggregate, in the provenance graph, its comment in the comment activity graph, and keeps it when the aggregate is deleted. The payload slots belong to the command only: the stored record has none of them."
    used_resource: str = _Field(default=..., title="Used resource", description="The IRI of the aggregate the activity used.")
    from_state_iri: _Optional[str] = _Field(default=None, title="From state IRI", description="The IRI of the state an aggregate left, on the comment a transition posted and on the transition\u0027s record. Defined here, so that the workflow module, which imports this one, uses it too. A state name in a workflow file is another thing: it has no IRI.")
    to_state_iri: _Optional[str] = _Field(default=None, title="To state IRI", description="The IRI of the state an aggregate entered, on the comment a transition posted and on the transition\u0027s record. Defined here beside from_state_iri.")
    transition_comment: _Optional[str] = _Field(default=None, title="Transition comment", description="The IRI of the comment the transition posted, when it had one.")
    released_principals: _Optional[list[str]] = _Field(default=None, title="Released principals", description="The principals an assignment or a clearing transition removed from the aggregate\u0027s assignees.")
    to_state: _Optional[str] = _Field(default=None, title="To state", description="The name of the state a transition enters. A stored record gives an IRI in to_state_iri.")
    expected_version: _Optional[str] = _Field(default=None, title="Expected version", description="The version of the aggregate the caller read; the move is made only if it still holds.")
    body_value: _Optional[str] = _Field(default=None, title="Body value", description="The text of the comment.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    was_associated_with: _Optional[list[str]] = _Field(default=None, title="Was associated with", description="A principal that carried out the activity.")
    service_agent: _Optional[str] = _Field(default=None, title="Service agent", description="The service agent that carried out the activity for the principal; it is also among `was_associated_with` and acted on the principal\u0027s behalf.")
    started_at_time: _Optional[datetime ] = _Field(default=None, title="Started at time", description="The time the activity started.")
    ended_at_time: _Optional[datetime ] = _Field(default=None, title="Ended at time", description="The time the activity ended.")
    generations: _Optional[list[Generation]] = _Field(default=None, title="Generations", description="The versions of entities the activity generated.")
    invalidations: _Optional[list[Invalidation]] = _Field(default=None, title="Invalidations", description="The versions of entities the activity invalidated.")


class Assignment(Activity):
    "One change of the assignees of an aggregate, as an activity: which aggregate it used, which principals it added and which it removed, when and by whom. The toolkit stores it as the activity of the commit that changes the assignees, in the provenance graph, and keeps it when the aggregate is deleted. The payload slots belong to the command only: the stored record has none of them."
    used_resource: str = _Field(default=..., title="Used resource", description="The IRI of the aggregate the activity used.")
    assigned_principals: _Optional[list[str]] = _Field(default=None, title="Assigned principals", description="The principals an assignment added to the aggregate\u0027s assignees.")
    released_principals: _Optional[list[str]] = _Field(default=None, title="Released principals", description="The principals an assignment or a clearing transition removed from the aggregate\u0027s assignees.")
    assigned_to: _Optional[list[str]] = _Field(default=None, title="Assigned to", description="The principals the aggregate is assigned to, each one who may read it. The toolkit owns the slot: only an assignment or a clearing transition changes it.")
    expected_version: _Optional[str] = _Field(default=None, title="Expected version", description="The version of the aggregate the caller read; the move is made only if it still holds.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    was_associated_with: _Optional[list[str]] = _Field(default=None, title="Was associated with", description="A principal that carried out the activity.")
    service_agent: _Optional[str] = _Field(default=None, title="Service agent", description="The service agent that carried out the activity for the principal; it is also among `was_associated_with` and acted on the principal\u0027s behalf.")
    started_at_time: _Optional[datetime ] = _Field(default=None, title="Started at time", description="The time the activity started.")
    ended_at_time: _Optional[datetime ] = _Field(default=None, title="Ended at time", description="The time the activity ended.")
    generations: _Optional[list[Generation]] = _Field(default=None, title="Generations", description="The versions of entities the activity generated.")
    invalidations: _Optional[list[Invalidation]] = _Field(default=None, title="Invalidations", description="The versions of entities the activity invalidated.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Workflow.model_rebuild()
WorkflowTransition.model_rebuild()
UnderWorkflow.model_rebuild()
Transition.model_rebuild()
Assignment.model_rebuild()
