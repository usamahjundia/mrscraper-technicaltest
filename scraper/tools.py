from typing import Type
from bs4 import BeautifulSoup
import dspy
import dataclasses

from pydantic import BaseModel

from scraper.tasks import ParseAndRefineDynamicModel, SchemaColumn
from scraper.utils import schema_builder


@dataclasses.dataclass
class State:
    is_browser_open: bool = False
    current_html: str = None
    datachunks_to_process: list[str] = []
    processed_data: list[dict] = []
    browsing_history: list[str] = []
    

def open_browser():
    """use this tool to open a browser, if it's not open previously"""
    pass

def close_browser():
    """this tool must be used last after everything is finished"""
    pass

def go_back():
    """use this tool to go back to the previous page in history after you're done with the current page"""
    pass

def retrieve_all_datachunks(css_selector: str, state: State) -> State:
    """use this tool to retrieve all relevant datachunks for data collecting, based on a css selector"""
    current_html = state
    soup = BeautifulSoup(current_html)
    chunks = soup.css.select(css_selector)
    if not chunks:
        print("warning: CSS selector fails to find any elements")
        # TODO: gracefully handle this later
    state.datachunks_to_process.extend(chunks)
    return state

def parse_all_datachunks(schema: Type[BaseModel], state: State) -> State:
    """use this tool to parse one or more data points from a data chunk element"""
    parser_module = ParseAndRefineDynamicModel(retries=3)
    for chunk in state.datachunks_to_process:
        parse_result: list[Type[BaseModel]] = parser_module(html_text=chunk, schema=schema) # pyright: ignore[reportInvalidTypeForm]
        if parse_result.success:
            state.processed_data.extend([p.model_dump()] for p in parse_result)
    # TODO handle failed process?
    return state

def click_pagination(css_selector: str) -> dict:
    """use this tool to click a pagination, usually on paginated lists or to reveal more data"""
    pass

def navigate_to_url():
    """navigate to a URL and switch pages."""
    pass

def make_observation():
    """use this first after navigating to make observation of the current page to decide what to do"""
    pass

def return_results():
    """after you're done with data gathering, use this tool to exit the tool calling flow and return the results to the user"""
    pass