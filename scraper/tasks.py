import datetime
import json
from enum import Enum
from typing import Any, Optional, Type, TypeVar

import dspy
from pydantic import BaseModel, Field, ValidationError, field_validator
from pydantic.networks import HttpUrl
from scraper.envs import API_KEY, BASE_URL, MODEL_NAME, EXPENSIVE_MODEL_NAME


lm = dspy.LM(MODEL_NAME, api_key=API_KEY, api_base=BASE_URL, max_tokens=32768)
dspy.configure(lm=lm)

expensive_lm = dspy.LM(
    EXPENSIVE_MODEL_NAME, api_key=API_KEY, api_base=BASE_URL, max_tokens=32768
)


TYPE_MAP = {
    "string": str,
    "int": int,
    "float": float,
    "bool": bool,
    "datetime": datetime.datetime,
}


class SchemaProperty(BaseModel):
    """defining a single property in a schema"""

    key: str
    datatype: str = Field(
        f"the data type of the property, one of: [{','.join([k for k in TYPE_MAP.keys()])}]"
    )
    is_list: bool = Field(
        "whether the property contains multiple values in a single object"
    )

    @field_validator("datatype", mode="before")
    @classmethod
    def convert_string_to_type(cls, v: str) -> str:
        if v in TYPE_MAP:
            return v
        raise ValidationError(
            f"Unexpected input: {v} should be any in [{','.join([k for k in TYPE_MAP.keys()])}]"
        )


class SchemaDescription(BaseModel):
    """\
    a list of properties containing their keys,
    types and other information to describe each property
    in a schema
    """

    properties: list[SchemaProperty]


class ParseUserQuery(dspy.Signature):
    """\
    given user query, infer the url and a natural language intent of what information they want to scrape.
    Enrich the intent with the user's context and the url's context where applicable.
    If specified clearly, construct a schema based on user's specification. 
    Else, describe the high level information to extract in the intent and leave the schema empty.
    """

    query: str = dspy.InputField()
    url: HttpUrl | str = dspy.OutputField()
    intent: str = dspy.OutputField(
        desc="natural language description of intent with context"
    )
    data_schema: SchemaDescription = dspy.OutputField(
        desc="a JSON schema description for a single object"
    )


class ChildDataElement(BaseModel):
    description: str
    relative_css_selector: str = Field(
        description=(
            "valid relative css selector to the value-containing element, carefully traversed step by step from the parent element"
            " child selector should target the element with the lowest possible hierarchy directly containing the value."
        )
    )
    attr_key: str | None = Field(
        default=None,
        description="attribute name if the value is contained in an attribute and not the text field, otherwise leave it empty",
    )
    schema_key: str = Field(
        description="key in the schema which maps to the value contained in this element"
    )


class DataContainingElement(BaseModel):
    """\
    a parent container element containing all the data elements relevant to the schema and intent.
    Find the parent element first, then determine the child elements.
    """

    description: str
    css_selector: str = Field(description="css selector to the parent element.")
    child_data_elements: list[ChildDataElement] = Field(
        description="child elements mapped to each column of the schema, located within parent element"
    )


class Pagination(BaseModel):
    """\
    pagination element for data access, used to reveal more data.
    Usual cases of pagination:
     - a numbered buttons in a row, sandwiched between 2 previous page and next page button
     - "load more.." buttons or similar
    """

    description: str
    css_selector: str = Field(
        description="css selector to the pagination element relative from the parent"
    )


class FindChildDataWithClues(dspy.Signature):
    """
    find the elements containing data relevant to each keys in the schema,
    based on hints from previous failures.
    """

    hint: str = dspy.InputField()
    html: str = dspy.InputField()
    json_schema: str = dspy.InputField()
    parent_element_selector: str = dspy.InputField()
    reasoning: str = dspy.OutputField(
        desc="For each schema related subelements, trace the html tree carefully from the parent node to the element containing the value."
    )
    children_elements: list[ChildDataElement] = dspy.OutputField(
        description="child elements mapped to each column of the schema"
    )


class FindDataElementAndPagination(dspy.Signature):
    """
    Attempt to find the data-containing element in an html text chunk, based on its relevance to the intent.
    Avoid using positional numberings, the css selectors must be general.
    The element should contain all of the data in the schema for one data point.
    Additionally, find relevant pagination elements.
    """

    intent: str = dspy.InputField()
    json_schema: str = dspy.InputField()
    hint: str | None = dspy.InputField(
        default=None,
        desc="Optional hint from previous execution to guide you to generate a better result.",
    )
    html: str = dspy.InputField()
    reasoning: str = dspy.OutputField(
        desc=(
            "Identify the parent element, then each individual child, then map out the relative selector path between them for each child. "
            "Do the same with the pagination, reason to find it if intent requests pagination handling"
        )
    )
    schema_proposal: SchemaDescription | None = dspy.OutputField(
        desc="propose a new schema if `json` schema is empty, use this schema to find the data element."
    )
    data_element: DataContainingElement | None = dspy.OutputField()
    pagination: list[Pagination] = dspy.OutputField(default_factory=list)
