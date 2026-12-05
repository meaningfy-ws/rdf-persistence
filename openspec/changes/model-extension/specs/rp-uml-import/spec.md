## ADDED Requirements

### Requirement: A drawn link from a toolkit class is reported

`rp-uml2linkml` SHALL report each drawn association end it does not generate because its holder is
a toolkit class, as a `toolkit-link-not-generated` line naming the class, the role and the toolkit
slot whose IRI it matches, or `none`. The kind SHALL NOT fail the run, and the written files SHALL
NOT change.

#### Scenario: a consumer link from the annotation
- **GIVEN** a model that draws a role `severity` from `oa:Annotation` to a class of its own
- **WHEN** the model is converted
- **THEN** the report holds `toolkit-link-not-generated Comment.severity matches none`, and the
  check passes when nothing else fails

#### Scenario: a link the toolkit already has
- **GIVEN** a model that draws `oa:hasTarget` from `oa:Annotation`
- **WHEN** the model is converted
- **THEN** the report line names the toolkit class `Comment` and `has_target` as the match
