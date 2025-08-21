from enum import Enum
import json
from typing import Optional, Type, TypeVar

import dspy
from pydantic import BaseModel, Field
from pydantic.networks import HttpUrl

lm = dspy.LM("openai/qwen3-4b", api_key="asdasds", api_base="http://127.0.0.1:8080", max_tokens=8192)
dspy.configure(lm=lm)


class TypeEnum(str, Enum):
    STRING = "string"
    INT = "int"
    FLOAT = "float"
    DATETIME = "datetime"


class SchemaColumn(BaseModel):
    """defining the key and datatype of a single column in a schema"""
    key: str
    datatype: TypeEnum = Field("the data type of the column")
    is_list: bool = Field()

class SchemaDescription(BaseModel):
    """description of individual rows in a schema for a single data point"""
    schema_columns: list[SchemaColumn]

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
    data_schema: list[SchemaColumn] = dspy.OutputField(
        desc="list of column descriptions for the schema"
    )

class Element(BaseModel):
    reasoning: str = Field("reasoning behind the element's relevance to the intent or schema")
    description: str = Field(
        description="short description of what the element contains / does"
    )
    css_selector: str = Field(
        description="CSS selector from the body of the html to the specified element"
    )

class RelevantSchemaElement(Element):
    """a higher level container element that visibly contains all the required data in the schema"""


class PaginationInfo(BaseModel):
    """pagination buttons like numbered list or next page buttons"""
    pagination_elements: list[Element]


class ElementAndPaginationInfo(BaseModel):
    proposed_schema: SchemaDescription = Field(
        description="proposed schema satisfying the intent based on the data found"
    )
    pagination_info: PaginationInfo = Field(description="pagination element directly related to viewing more schema-relevant elements")
    elements_containing_data: list[RelevantSchemaElement] = Field(
        description="one or more high level container that contains all of the other components with the data"
    )


class FindElementAndPagination(dspy.Signature):
    """\
    based on the schema and intent, find a high level element that contains ALL of the requested data.
    prioritize finding a higher level containers that encompassess all other elements containing the individual data.
    """

    intent: str = dspy.InputField()
    data_schema: str = dspy.InputField(
        desc="JSON schema of the data"
    )
    html_chunk: str = dspy.InputField()
    element_and_pagination: ElementAndPaginationInfo = dspy.OutputField()

class ConsolidateElementAndPagination(dspy.Signature):
    """\
    consolidate together gathered paginations and data elements
    based on the original intent.
    Output paginations that are actually relevant and 
    data elements that are general and contains all the required data.
    Based on the findings, also determine a final schema to update the current schema.
    """
    intent: str = dspy.InputField(desc="user intention about what kind of data they are looking for")
    current_schema: str = dspy.InputField(
        desc="JSON schema of the data"
    )
    all_schema_proposals: list[SchemaDescription] = dspy.InputField()
    all_pagination_elements: list[PaginationInfo] = dspy.InputField()
    all_data_elements: list[RelevantSchemaElement] = dspy.InputField()
    consolidated_element: RelevantSchemaElement = dspy.OutputField(
        desc="a final element, high level enough to encompass the information for a row of the schema"
    )
    consolidated_pagination: list[PaginationInfo] = dspy.OutputField(
        desc="a set of pagination elements that allows getting more data"
    )
    consolidated_schema: SchemaDescription = dspy.OutputField(
        desc="a finalized schema, improving upon the current schema based on additional found data directly relevant to intent"
    )

class WebsiteObservation(BaseModel):
    """observation of elements relevant to the task"""
    pagination_elements: list[PaginationInfo] = Field(description="pagination elements that may be related to getting more results to scrape")
    data_elements: RelevantSchemaElement = Field(description="A detail of an element in the page that contains the relevant data to scrape. May contain more than one data points.")
    observed_schema: SchemaDescription = Field(description="final data schema updated after observing the html structure")



class ParseJSONDataFromHTML(dspy.Signature):
    """\
    parse json objects from the html, based on a json schema.
    There may be multiple data contained, output them as separate json objects.
    """
    json_schema: str = dspy.InputField()
    html_text: str = dspy.InputField()
    hint: str = dspy.InputField(desc="Hint from previous failures. Use as guide to generate a better output")
    json_objects: list[str] = dspy.OutputField(desc="list of extracted data points, formatted as json objects")

T = TypeVar('T', bound=BaseModel)

class ParseAndRefineDynamicModel(dspy.Module):
    def __init__(self, retries: int = 3):
        self._module = dspy.ChainOfThought(ParseJSONDataFromHTML)
        self._retries = retries
    def forward(self, html_text: str, schema: Type[T]):
        parsed_objects = self._module(json_schema=schema.model_json_schema(), html_text=html_text, hint="No hints. This is the first run.").json_objects
        hint = ""
        retry=False
        for i in range(self._retries):
            try:
                if retry:
                    parsed_objects = self._module(json_schema=schema.model_json_schema(), html_text=html_text, hint=hint).json_objects
                parsed_objects = [schema.model_validate(json.loads(o)) for o in parsed_objects]
                return dspy.Prediction(json_objects=parsed_objects, success=True)
            except Exception as ex:
                print("reformat failed, last output:", parsed_objects)
                hint = str(ex)
                retry=True
        return dspy.Prediction(json_objects=parsed_objects, success=False)
                
        

# # hacky way of making a module whose signature has a dynamically determined output
# # god bless dspy.Refine!
# class ValidatedDynamicSignatureModule(dspy.Module):
#     def __init__(self, schema: Type[T]):
#         self._schema = schema
#         # self._module = dspy.Refine(dspy.Predict(ParseDynamicModelFromHTML), N=3, reward_fn=create_validation_reward_fn(self._schema), threshold=1.0, fail_count=1)
#         self._module = dspy.Predict(ParseDynamicModelFromHTML)
#     def forward(self, html_text: str) -> list[str]:
#         json_schema = self._schema.model_json_schema()
#         result = self._module(
#             html=html_text,
#             json_schema=json_schema
#         ).json_objects
#         return result
        


# class NameAndDescription(BaseModel):
#     """name and description of a data or information"""
#     name: str
#     description: str

# class Action(BaseModel):
#     """class that describes a single action with its input output details"""
#     action: str = Field(description="the name of the action")
#     description: str = Field(description="high level description of what the action does")
#     inputs: list[NameAndDescription]
#     outputs: list[NameAndDescription]


# # class ActionPlan()
    

# class PlanScrapingOperation(dspy.Signature):
#     """\
#     Plan a sequence of actions, based on intent, observation, and a defined action space with the goal of
#     retrieving data from a website. 
#     """
#     intent: str = dspy.InputField(desc="description of user's data extraction intent")
#     observation: WebsiteObservation = dspy.InputField()
#     action_space: list[Action] = dspy.InputField()
#     plan: list[ActionPlan] = dspy.OutputField(desc="Sequence of plans to do, based on the observation, to a")