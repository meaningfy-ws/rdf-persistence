"""gen-pydantic in split mode: one module per schema module, metadata off, the toolkit's templates (PD-24).

The stock generator lacks thirteen things the toolkit needs, and this module adds them:

* a class's ``is_a`` parent is its first base, in whatever module the parent is declared; the
  stock generator puts an imported parent last, which no MRO allows next to its mixins (#242);
* the module refers to the capitalised names it imports from ``pydantic``, ``typing``,
  ``decimal`` and ``enum`` under ``_`` aliases (``_Field``, ``_Optional``), so a schema class
  named ``Field`` shadows nothing (#243);

* the metamodel's classes are imported from the toolkit's package, never regenerated: from
  ``<python_package>.<module>`` inside the toolkit's own runs, the ``python_package`` annotation of
  the module saying where its classes live, and from the ``public_package`` of ``rp.yaml`` (DEC-6,
  DEC-7) in an application's run; the classes of a module of another target that names its
  ``python_package`` are imported from there too, never regenerated (PD-3);
* enum members are named after the permissible-value keys in UPPER_SNAKE case, not after the titles;
* ``exactly_one_of``, ``any_of`` and ``unique_keys`` become model validators (``pydantic_validators``);
* a slot annotated ``internal: true`` carries ``json_schema_extra={"rp_internal": True}`` (the
  ``attribute.py.jinja`` template), which the API layer reads; the slot is still dumped, because the
  mapper must persist it;
* a slot annotated ``secret: true`` (``GenerationAnnotation``) is declared ``repr=False``, so its value
  stays out of the repr of the class;
* a slot annotated ``strict: true`` is declared ``strict=True``: pydantic then takes no coerced value
  (``"123"`` or ``true`` for a number);
* a LinkML type annotated ``python_import: <module>`` whose ``repr`` names a class (``SparqlTerm``)
  generates ``from <module> import <repr>``, so a field ranging over the type has that class;
* a slot annotated ``default_instance: 'true'`` is declared ``Field(default_factory=<Range>)``, so a group
  of settings is never absent (the hard check refuses a slot whose range cannot be built with no argument);
* the ``ifabsent: string(a, b, ...)`` of a multivalued slot is the default list ``['a', 'b']``; the
  stock generator writes the one string ``"a, b"`` on a list field, and any other form is refused;
* a slot whose alias is no Python name (``rp.step``) is named after the slot, and keeps the alias;
* a slot annotated ``field_name: slot`` (``GenerationAnnotation``, D-52) with an identifier alias (``schema``) is
  named after the slot too, and keeps the alias; every other field keeps the stock name.
"""
