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
from rdf_persistence import (
    AggregateRoot,
    Described,
    LangString,
    MembershipRule,
    Principal,
    ReferenceCollection,
    Tracked,
    UnderWorkflow
)


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence import RpModel as ConfiguredBaseModel

linkml_meta = None

class Genre(str, _Enum):
    "The literary genres a book can belong to."
    FICTION = "fiction"
    "Invented narrative."
    NONFICTION = "nonfiction"
    "Factual writing."
    POETRY = "poetry"
    "Verse."



class Book(UnderWorkflow, Tracked, Described, AggregateRoot):
    "A book held by a library; an aggregate root that owns its chapters."
    isbn: _Optional[str] = _Field(default=None, title="ISBN", description="The International Standard Book Number of the book.")
    titles: _Optional[list[LangString]] = _Field(default=None, title="Titles", description="The book\u0027s titles, each in the language it was written in (langstring-support PD-18).")
    authors: _Optional[list[str]] = _Field(default=None, title="Authors", description="The names of the book\u0027s authors.")
    published: _Optional[date] = _Field(default=None, title="Publication date", description="The date the book was published.")
    genre: _Optional[Genre] = _Field(default=None, title="Genre", description="The literary genre of the book.")
    chapters: _Optional[list[Chapter]] = _Field(default=None, title="Chapters", description="The chapters of the book; they live in the book\u0027s graph.")
    shelf: _Optional[str] = _Field(default=None, title="Shelf", description="The shelf the book stands on, another aggregate, stored as its IRI.")
    sequel_of: _Optional[str] = _Field(default=None, title="Sequel of", description="The book this one follows, another aggregate, stored as its IRI.")
    written_by: _Optional[str] = _Field(default=None, title="Written by", description="The author of the book, another aggregate, stored as its IRI.")
    formats: _Optional[list[DigitalFormat | PrintFormat]] = _Field(default=None, title="Formats", description="The formats the book is published in; they live in the book\u0027s graph.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")
    workflow_status: _Optional[str] = _Field(default=None, title="Workflow status", description="The current state of the aggregate, the IRI of a state of its workflow.")
    assigned_to: _Optional[list[str]] = _Field(default=None, title="Assigned to", description="The principals the aggregate is assigned to, each one who may read it. The toolkit owns the slot: only an assignment or a clearing transition changes it.")


class Shelf(ReferenceCollection, Tracked, Described, AggregateRoot):
    "A shelf of the library; an aggregate root that books are placed on, and a collection of the books it names."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")
    member_class: str = _Field(default=..., title="Member class", description="The schema name of the class of the aggregates the collection collects.")
    has_part: _Optional[list[str]] = _Field(default=None, title="Has part", description="The IRIs of the aggregates the collection names as its members.")
    membership_rule: _Optional[MembershipRule] = _Field(default=None, title="Membership rule", description="The rule that says which aggregates of the member class belong to the collection.")
    nests: _Optional[bool] = _Field(default=None, title="Nests", description="Whether the collection may hold collections of its own class and member class as members, to any depth. Absent means false.")


class SpecialShelf(Shelf):
    "A shelf kept apart; a subclass collection with no path of its own, so the shelves\u0027 route serves it."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")
    member_class: str = _Field(default=..., title="Member class", description="The schema name of the class of the aggregates the collection collects.")
    has_part: _Optional[list[str]] = _Field(default=None, title="Has part", description="The IRIs of the aggregates the collection names as its members.")
    membership_rule: _Optional[MembershipRule] = _Field(default=None, title="Membership rule", description="The rule that says which aggregates of the member class belong to the collection.")
    nests: _Optional[bool] = _Field(default=None, title="Nests", description="Whether the collection may hold collections of its own class and member class as members, to any depth. Absent means false.")


class StudyShelf(Shelf):
    "A shelf of the study room; a subclass collection served at a path of its own."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")
    member_class: str = _Field(default=..., title="Member class", description="The schema name of the class of the aggregates the collection collects.")
    has_part: _Optional[list[str]] = _Field(default=None, title="Has part", description="The IRIs of the aggregates the collection names as its members.")
    membership_rule: _Optional[MembershipRule] = _Field(default=None, title="Membership rule", description="The rule that says which aggregates of the member class belong to the collection.")
    nests: _Optional[bool] = _Field(default=None, title="Nests", description="Whether the collection may hold collections of its own class and member class as members, to any depth. Absent means false.")


class BookCollection(ReferenceCollection, Described, AggregateRoot):
    "A collection of books, whose member class is fixed to Book by a slot usage."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    member_class: _Literal["Book"] = _Field(default=..., title="Member class", description="The schema name of the class of the aggregates the collection collects.")
    has_part: _Optional[list[str]] = _Field(default=None, title="Has part", description="The IRIs of the aggregates the collection names as its members.")
    membership_rule: _Optional[MembershipRule] = _Field(default=None, title="Membership rule", description="The rule that says which aggregates of the member class belong to the collection.")
    nests: _Optional[bool] = _Field(default=None, title="Nests", description="Whether the collection may hold collections of its own class and member class as members, to any depth. Absent means false.")


class Display(Tracked, Described, AggregateRoot):
    "A display of the library, featuring several books through a slot that is single-valued where it is declared."
    features: list[str] = _Field(default=..., title="Features", description="A book a display features, another aggregate, stored as its IRI; single-valued where declared.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class Author(Tracked, Described, AggregateRoot):
    "An author of the library; an aggregate root that books point at, and that cannot be deleted while a book still does."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class LendingItem(AggregateRoot):
    "Something the library lends; an abstract aggregate root, so a loan points at any of its kinds by IRI."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")


class Magazine(LendingItem, Tracked, Described):
    "A magazine the library lends; a concrete kind of item."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class SpecialIssue(Magazine):
    "A magazine issue on one theme; a subclass with no path of its own, so its parent\u0027s route serves it."
    theme: _Optional[str] = _Field(default=None, title="Theme", description="The theme of a special issue.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class Pamphlet(LendingItem, Tracked, Described):
    "A pamphlet the library lends; a concrete kind of item."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class Loan(Tracked, Described, AggregateRoot):
    "A loan of an item; an aggregate root that points at the item, of whichever kind, by IRI."
    lends: str = _Field(default=..., title="Lends", description="The item the loan is of, another aggregate, abstract or concrete, stored as its IRI.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class Term(Tracked, Described, AggregateRoot):
    "A term of a vocabulary the library keeps; its label and definition are language strings."
    term_labels: _Optional[list[LangString]] = _Field(default=None, title="Term labels", description="The names of a term, each in a language; the label slot a summary shows first (D-36).")
    definition: _Optional[LangString] = _Field(default=None, title="Definition", description="What a term means, in each language it is given.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


class Chapter(Described):
    "A chapter of a book, known by its number rather than a label; part of the book\u0027s aggregate. It owns its notes."
    number: _Optional[int] = _Field(default=None, title="Chapter number", description="The position of a chapter in its book.")
    notes: _Optional[list[Note | MarginNote]] = _Field(default=None, title="Notes", description="The notes on a chapter; they live in the book\u0027s graph.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: _Optional[str] = _Field(default=None, title="Label", description="The preferred label of the object.")  # type: ignore[assignment]
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


class Note(Described):
    "A short note on a chapter, with a label of its own."
    __rp_member__: _ClassVar[bool] = True

    text: _Optional[str] = _Field(default=None, title="Text", description="The text of a note.")
    about: _Optional[str] = _Field(default=None, title="About", description="The book a note is about, another aggregate, stored as its IRI.")
    shade: _Optional[str] = _Field(default=None, title="Shade", description="The colour of the note\u0027s paper.")
    class_: _Optional[list[str]] = _Field(default=None, alias="class", title="Class", description="The classes a note is filed under, a name that is a Python keyword.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


class MarginNote(Note):
    "A note written in the margin of a chapter; a subclass of the note, kept with its side."
    __rp_member__: _ClassVar[bool] = True

    margin_side: _Optional[str] = _Field(default=None, title="Margin side", description="The side of the page a margin note is written on.")
    text: _Optional[str] = _Field(default=None, title="Text", description="The text of a note.")
    about: _Optional[str] = _Field(default=None, title="About", description="The book a note is about, another aggregate, stored as its IRI.")
    shade: _Optional[str] = _Field(default=None, title="Shade", description="The colour of the note\u0027s paper.")
    class_: _Optional[list[str]] = _Field(default=None, alias="class", title="Class", description="The classes a note is filed under, a name that is a Python keyword.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: str = _Field(default=..., title="Label", description="The preferred label of the object.")
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


class Format(Described):
    "A format a book is published in; abstract, so a part is always one of its kinds."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: _Optional[str] = _Field(default=None, title="Label", description="The preferred label of the object.")  # type: ignore[assignment]
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


class PrintFormat(Format):
    "A printed format of a book, with its page count and the author who printed it."
    __rp_member__: _ClassVar[bool] = True

    pages: _Optional[int] = _Field(default=None, title="Pages", description="The number of pages of a print format.")
    printed_by: _Optional[str] = _Field(default=None, title="Printed by", description="The author who printed a print format, another aggregate, stored as its IRI.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: _Optional[str] = _Field(default=None, title="Label", description="The preferred label of the object.")  # type: ignore[assignment]
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


class DigitalFormat(Format):
    "A digital format of a book, with its size and the checksums of its files; it owns them."
    __rp_member__: _ClassVar[bool] = True

    file_size: _Optional[int] = _Field(default=None, title="File size", description="The size of a digital format, in megabytes.")
    checksums: _Optional[list[Checksum]] = _Field(default=None, title="Checksums", description="The checksums of the files of a digital format; they live in the book\u0027s graph.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: _Optional[str] = _Field(default=None, title="Label", description="The preferred label of the object.")  # type: ignore[assignment]
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


class Checksum(Described):
    "A checksum of a digital file, by its algorithm; part of the book\u0027s aggregate."
    algorithm: _Optional[str] = _Field(default=None, title="Algorithm", description="The algorithm that computed a checksum.")
    value: _Optional[str] = _Field(default=None, title="Value", description="The value of a checksum.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    label: _Optional[str] = _Field(default=None, title="Label", description="The preferred label of the object.")  # type: ignore[assignment]
    description: _Optional[str] = _Field(default=None, title="Description", description="A free-text description of the object.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Book.model_rebuild()
Shelf.model_rebuild()
SpecialShelf.model_rebuild()
StudyShelf.model_rebuild()
BookCollection.model_rebuild()
Display.model_rebuild()
Author.model_rebuild()
LendingItem.model_rebuild()
Magazine.model_rebuild()
SpecialIssue.model_rebuild()
Pamphlet.model_rebuild()
Loan.model_rebuild()
Term.model_rebuild()
Chapter.model_rebuild()
Note.model_rebuild()
MarginNote.model_rebuild()
Format.model_rebuild()
PrintFormat.model_rebuild()
DigitalFormat.model_rebuild()
Checksum.model_rebuild()
