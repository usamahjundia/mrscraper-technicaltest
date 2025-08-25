import json
from dataclasses import dataclass, field
from time import sleep
from typing import Any, Literal, Type

import dspy
import zendriver as zd
from bs4 import BeautifulSoup
from html_chunking import get_html_chunks
from pydantic import BaseModel, ConfigDict

from scraper.tasks import (
    DataContainingElement,
    FindChildDataWithClues,
    FindDataElementAndPagination,
    Pagination,
    ParseUserQuery,
    SchemaDescription,
    expensive_lm,
)
from scraper.utils import clean_html, schema_builder


@dataclass
class CurrentGoal:
    intent: str
    url: str
    schema: SchemaDescription | None


@dataclass
class ParsingStrategy:
    data_model: DataContainingElement


@dataclass
class PaginationStrategy:
    has_pagination: bool
    pagination: list[Pagination]
    pagination_strategy: Literal["page_numbers", "button"]


@dataclass
class Brain:
    plan: list[str]
    executed_actions: list[str]
    reflections: list[str]


@dataclass
class ExecutionResult:
    success: bool
    description: str


@dataclass
class State:
    task_done: bool = False
    current_goal: CurrentGoal = None
    parsing_strategy: ParsingStrategy = None
    pagination_strategy: PaginationStrategy = None
    last_execution_result: ExecutionResult = None
    browser_open: bool = False
    browser: zd.Browser = None
    tab: zd.Tab = None
    current_html: str = ""
    raw_current_html: str = ""
    processed_data: list[dict] = field(default_factory=list)
    unvalidated_data: list[dict] = field(default_factory=list)


@dataclass
class DataElementValidation:
    key: str
    css_selector: str
    attr: str | None
    found: bool
    attr_valid: bool


@dataclass
class DataContainingElementValidation:
    parent_element_found: bool = False
    css_selector: str = ""
    missing_keys: list[str] = field(default_factory=list)
    children: list[DataElementValidation] = field(default_factory=list)


def understand_user_query(user_query: str, state: State) -> State:
    """infer the user's needs and wants from their query"""
    query_parser = dspy.ChainOfThought(ParseUserQuery)
    parser_output = query_parser(query=user_query)
    goal = CurrentGoal(
        intent=parser_output.intent,
        url=parser_output.url,
        schema=parser_output.data_schema,
    )
    state.last_execution_result = ExecutionResult(
        success=True,
        description="Parsed results from data succesfully",
    )
    state.current_goal = goal
    return state


def fix_whitespaces(string: str) -> str:
    pieces = string.split()
    pieces = [p.strip() for p in pieces]
    return " ".join(pieces)


def thinking_node(state: State) -> State:
    """formulate next plans based on previous run results"""
    return state


async def navigate_to_url(url: str, state: State) -> State:
    """given an url, navigate there and store the html content of the URL"""
    if not state.browser_open:
        browser = await zd.start()
    else:
        browser = state.browser
    tab = await browser.get(url)
    while True:
        doc_readystate = await tab.evaluate("document.readyState")
        if doc_readystate == "complete":
            break
        await tab.sleep(0.1)
    html_content = await tab.get_content()
    cleaned_html = clean_html(html_content)
    state.current_html = cleaned_html
    state.raw_current_html = html_content
    await browser.stop()
    return state


def validate_selectors(
    html: str,
    data_element: DataContainingElement,
    schema_keys: list[str],
) -> DataContainingElementValidation:
    parent_css_selector = data_element.css_selector
    soup = BeautifulSoup(html, "lxml")
    parent_element = soup.css.select(parent_css_selector)
    retdict = DataContainingElementValidation(parent_element_found=False)
    if not len(parent_element):
        return retdict
    parent_element = parent_element[0]
    retdict.parent_element_found = True
    if data_element.child_data_elements is not None:
        for child in data_element.child_data_elements:
            child_css = child.relative_css_selector
            child_key = child.schema_key
            child_attr = child.attr_key
            child_retdict = DataElementValidation(
                key=child_key,
                attr=child_attr,
                found=False,
                attr_valid=False,
                css_selector=child_css,
            )
            child_element = parent_element.css.select_one(child_css)
            if child_element is None:
                retdict.children.append(child_retdict)
                continue
            child_retdict.found = True
            if (child_attr is not None) and child_attr not in child_element.attrs:
                retdict.children.append(child_retdict)
                continue
            child_retdict.attr_valid = True
            retdict.children.append(child_retdict)
    found_keys = [c.key for c in retdict.children if c.found]
    missing_keys = set(schema_keys) - set(found_keys)
    retdict.missing_keys = list(missing_keys)
    return retdict


def get_schema_keys(schema: Type[BaseModel] | SchemaDescription) -> list[str]:
    if isinstance(schema, SchemaDescription):
        schema_keys = set([p.key for p in schema.properties])
    else:
        schema_keys = set(schema.model_fields.keys())
    return schema_keys


def hint_from_validation(
    validation_result: DataContainingElementValidation, schema_keys: list[str]
) -> str:
    if not validation_result.parent_element_found:
        return f"The previous parent selector failed to find any elements. \nPrevious parent selector: {validation_result.css_selector}"
    report_string = "The previous parent selector succesfully finds elements."

    # everything is missing, ignore any extra keys for now
    # the llm should be smart enough for that. i think.
    if len(validation_result.missing_keys) == len(schema_keys):
        report_string += (
            "\nThe parent element does not contain any child elements containing "
            "value mapped to each property in the schema. All the child selectors are broken. "
            f"Previous parent selector: {validation_result.css_selector}"
        )
        return report_string
    for child in validation_result.children:
        if not child.found:
            report_string += (
                f"\nFailed to find element corresponding to property {child.key} in the schema."
                f"\n\tPrevious selector for this key: {child.css_selector}."
            )
        elif (child.attr is not None) and (not child.attr_valid):
            report_string += (
                f"\nChild element for property {child.key} in the schema found but attribute name is invalid."
                f"\n\tPrevious selector for this key: {child.css_selector}.\n\tPrevious attribute name: {child.attr}"
            )
        else:
            if child.attr is None:
                report_string += f"\nChild element for property {child.key} is found succesfully.\n\tPrevious selector for this key: {child.css_selector}"
            else:
                report_string += (
                    f"\nChild element for property {child.key} is found succesfully and the attribute is valid."
                    f"\n\tPrevious selector for this key: {child.css_selector}"
                    f"\n\tPrevious attribute for this key: {child.attr}"
                )

    if len(validation_result.missing_keys):
        report_string += f"\nMissing keys: {validation_result.missing_keys}"
    return report_string


def check_validation_all_ok(validation_result: DataContainingElementValidation) -> bool:
    check = []
    check.append(validation_result.parent_element_found)
    check.append(len(validation_result.missing_keys) == 0)
    for child in validation_result.children:
        check.append(child.found)
        if child.attr is not None:
            check.append(child.attr_valid)
    return all(check)


def understand_page_layout_v2(state: State) -> State:
    """understand the layout of the current page before planning any scraping"""
    CALL_COUNT_LIMIT = 20
    html = state.current_html
    html_parser = dspy.Predict(FindDataElementAndPagination)
    child_parser = dspy.Predict(FindChildDataWithClues)
    chunks = get_html_chunks(
        html, max_tokens=4096, is_clean_html=True, attr_cutoff_len=0
    )
    schema_description = state.current_goal.schema
    json_schema = (
        schema_builder(schema_description).model_json_schema()
        if schema_description is not None
        else "Schema is not provided. Propose a schema."
    )
    call_count = 0
    for chunk in chunks:
        parser_output = html_parser(
            intent=state.current_goal.intent,
            json_schema=json_schema,
            html=chunk,
            hint=None,
        )
        proposed_schema = parser_output.schema_proposal
        data_element = parser_output.data_element
        pagination = parser_output.pagination
        # i dont like relying on the model's strengths but if it
        # doesnt find a data element, there is nothing we can do about it
        if data_element is None:
            print("date element is none?")
            continue
        # probably happens if the user dont know what to do
        # and the page doesnt show anything worthy to propose a schema
        # skip this probably
        if schema_description is None and proposed_schema is None:
            print("no schema at all")
            continue
        # gonna always assume the proposed one is better
        schema_keys = get_schema_keys(
            proposed_schema if proposed_schema is not None else schema_description
        )
        if proposed_schema is not None:
            schema = schema_builder(proposed_schema)
            json_schema = schema.model_json_schema()
        validation_result = validate_selectors(html, data_element, schema_keys)
        if check_validation_all_ok(validation_result):
            parsing_strategy = ParsingStrategy(data_model=data_element)
            pagination_strategy = PaginationStrategy(
                has_pagination=len(pagination),
                pagination=pagination,
                pagination_strategy="button",
            )
            if proposed_schema is not None:
                state.current_goal.schema = proposed_schema
            state.pagination_strategy = pagination_strategy
            state.parsing_strategy = parsing_strategy
            return state
        sleep(0.5)  # avoid making requests immediately to avoid overloading openrouter
        for attempt in range(3):
            hint = hint_from_validation(
                validation_result=validation_result, schema_keys=schema_keys
            )
            # CSS selector does not find parent element:
            if not validation_result.parent_element_found or (
                validation_result.parent_element_found
                and (len(validation_result.missing_keys) == len(schema_keys))
            ):
                parser_output = html_parser(
                    intent=state.current_goal.intent,
                    hint=hint,
                    json_schema=json_schema,
                    html=chunk,
                )
                call_count += 1
                temp_proposed_schema = parser_output.schema_proposal
                temp_data_element = parser_output.data_element
                temp_pagination = parser_output.pagination
                if temp_proposed_schema is not None:
                    temp_schema = schema_builder(proposed_schema)
                else:
                    temp_schema = schema
                temp_schema_keys = get_schema_keys(temp_schema)
                validation_result = validate_selectors(
                    chunk=temp_data_element, schema_keys=temp_schema_keys
                )
                if check_validation_all_ok(validation_result):
                    parsing_strategy = ParsingStrategy(data_model=temp_data_element)
                    pagination_strategy = PaginationStrategy(
                        has_pagination=len(temp_pagination),
                        pagination=temp_pagination,
                        pagination_strategy="button",
                    )
                    state.pagination_strategy = pagination_strategy
                    state.parsing_strategy = parsing_strategy
                    if temp_proposed_schema is not None:
                        state.current_goal.schema = temp_proposed_schema
                    return state
                if call_count >= CALL_COUNT_LIMIT:
                    return state

            # outside of above, there should only be cases of missing and / or invalid selectors / hrefs
            soup = BeautifulSoup(chunk, "lxml")
            parent_element = soup.css.select_one(data_element.css_selector)
            parent_html = str(parent_element)
            focused_search_result = child_parser(
                hint=hint,
                html=parent_html,
                json_schema=json_schema,
                parent_element_selector=data_element.css_selector,
            )
            call_count += 1
            temp_data_element = data_element.copy()
            temp_data_element.child_data_elements = (
                focused_search_result.children_elements
            )
            validation_result = validate_selectors(
                chunk, temp_data_element, schema_keys
            )
            if check_validation_all_ok(validation_result):
                parsing_strategy = ParsingStrategy(data_model=temp_data_element)
                pagination_strategy = PaginationStrategy(
                    has_pagination=len(pagination),
                    pagination=pagination,
                    pagination_strategy="button",
                )
                state.pagination_strategy = pagination_strategy
                state.parsing_strategy = parsing_strategy
                if proposed_schema is not None:
                    state.current_goal.schema = proposed_schema
                return state
            if call_count >= CALL_COUNT_LIMIT:
                return state
            sleep(0.5)
    print("somehow it ended up here")
    dspy.inspect_history(10)
    # need to think of a much better fallback but this'll do
    state.pagination_strategy = PaginationStrategy(
        has_pagination=len(pagination) > 0,
        pagination=pagination,
        pagination_strategy="button",
    )
    state.parsing_strategy = ParsingStrategy(
        data_model=data_element
    )
    return state


async def click_pagination(pagination: Pagination, state: State) -> State:
    css_selector = pagination.css_selector
    element = await state.tab.query_selector(css_selector)
    if element is None:
        return state
    await element.click()
    await state.tab.sleep(1.05)
    return state


def scrape_data(state: State) -> State:
    """attempt to parse data based on previous understanding of a page"""

    parsing_strategy = state.parsing_strategy
    current_goal = state.current_goal
    parent_selector = parsing_strategy.data_model.css_selector
    schema = current_goal.schema
    element = parsing_strategy.data_model

    html_doc = state.current_html
    if schema is None:
        raise NotImplementedError()
    if html_doc is None or not html_doc:
        return state

    schema_dict = {sc.key: sc for sc in schema.properties}

    DynamicSchema = schema_builder(schema)

    soup = BeautifulSoup(html_doc, "lxml")
    for parent_element in soup.css.select(parent_selector):
        keyvalpairs = []
        for child in element.child_data_elements:
            child_selector = child.relative_css_selector
            attr_key = child.attr_key
            schema_key = child.schema_key
            is_list = schema_dict[schema_key].is_list
            child_elmt = parent_element.css.select(child_selector)
            child_content = []
            for ce in child_elmt:
                if attr_key is not None:
                    text = ce.attrs[attr_key]
                    child_content.append(text)
                else:
                    text = ce.get_text(separator="<valuesep>", strip=True).split(
                        "<valuesep>"
                    )
                    child_content.extend(text)
            # to filter out weirdga whitespaces in child texts
            child_content = [fix_whitespaces(cc) for cc in child_content]
            child_content = [f'"{cc}"' for cc in child_content]
            if is_list:
                keyvalpairs.append(f'"{schema_key}": [{",".join(child_content)}]')
            else:
                if len(child_content) > 1:
                    val = child_content[0]
                elif len(child_content) == 1:
                    val = child_content[0]
                else:
                    val = '"null"'
                keyvalpairs.append(f'"{schema_key}": {val}')
        json_string = "{" + ",".join(keyvalpairs) + "}"
        # TODO:
        # handle extreme cases with LLM parsing IF and only IF everything fails
        try:
            json_object = json.loads(json_string)
            state.unvalidated_data.append(json_object)
            validated_object = DynamicSchema.model_validate_json(json_string)
            state.processed_data.append(validated_object.model_dump())
        except Exception as ex:
            print(f"Validation error: {ex}, input: {json_string}")
    return state
