"""The terms of the form hints (DEC-9, D-10), fixed in one table, ``FORM_TERMS``.

The terms are those of SHACL 1.2 UI (Working Draft of 1 December 2026, DD-18). The shapes extension
writes them and the hard rule ``form_hints`` accepts only their names; neither imports the other.
"""

from typing import NamedTuple

from rdflib import URIRef

SHUI = "http://www.w3.org/ns/shacl-ui/"


class FormTerms(NamedTuple):
    """The three predicates and the editor and viewer names an annotation may use, each with its term."""

    read_only: URIRef
    editor: URIRef
    viewer: URIRef
    editors: dict[str, URIRef]
    viewers: dict[str, URIRef]


def _terms(names: dict[str, str]) -> dict[str, URIRef]:
    """Each annotation name with the IRI of the term of the draft it stands for."""
    return {name: URIRef(f"{SHUI}{local}") for name, local in names.items()}


FORM_TERMS = FormTerms(
    read_only=URIRef(f"{SHUI}readOnly"),
    editor=URIRef(f"{SHUI}editor"),
    viewer=URIRef(f"{SHUI}viewer"),
    editors=_terms(
        {
            "autoComplete": "AutoCompleteEditor",
            "blankNode": "BlankNodeEditor",
            "boolean": "BooleanEditor",
            "datePicker": "DatePickerEditor",
            "dateTimePicker": "DateTimePickerEditor",
            "details": "DetailsEditor",
            "enumSelect": "EnumSelectEditor",
            "instancesSelect": "InstancesSelectEditor",
            "iri": "IRIEditor",
            "numberField": "NumberFieldEditor",
            "richText": "RichTextEditor",
            "subClass": "SubClassEditor",
            "textArea": "TextAreaEditor",
            "textAreaWithLang": "TextAreaWithLangEditor",
            "textField": "TextFieldEditor",
            "textFieldWithLang": "TextFieldWithLangEditor",
        }
    ),
    viewers=_terms(
        {
            "blankNode": "BlankNodeViewer",
            "details": "DetailsViewer",
            "html": "HTMLViewer",
            "hyperlink": "HyperlinkViewer",
            "image": "ImageViewer",
            "iri": "IRIViewer",
            "label": "LabelViewer",
            "langString": "LangStringViewer",
            "literal": "LiteralViewer",
            "valueTable": "ValueTableViewer",
        }
    ),
)
