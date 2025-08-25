import asyncio
from scraper.toolsv2 import ExecutionResult, State, navigate_to_url, scrape_data, understand_page_layout_v2, understand_user_query
from scraper.utils import schema_builder

# I should make it a graph but maybe later
def start_workflow(user_query: str) -> State:
    state = State()
    state = understand_user_query(user_query=user_query, state=state)
    last_run_status = state.last_execution_result
    # somehow it fails grabbing a URL, idk what else can fail this
    # low priority to handle, focus on higher level orchestration
    # anyhow, in a graph, this should point back to requesting further query
    if not last_run_status.success:
        return state
    state: State = asyncio.run(navigate_to_url(state.current_goal.url, state))
    last_run_status = state.last_execution_result
    # failure case if the URL is un navigable
    # ask the user to revise the URL. I will assume the query is correct 
    # for simplicity
    # In a graph, this should move back to requesting query
    if not last_run_status.success:
        return state
    state = understand_page_layout_v2(state=state)
    last_run_status = state.last_execution_result
    
    if state.parsing_strategy is not None and state.parsing_strategy.data_model is not None:
        print("CSS Selectors:")
        print(f" - parent: {state.parsing_strategy.data_model.css_selector}")
        print(" - children: ")
        for child in state.parsing_strategy.data_model.child_data_elements:
            print(f"   - {child.schema_key}: {child.relative_css_selector}")
    
    # failure case: it finds no element nor pagination
    # meaning probably the user specified the wrong url for the intent
    # In a graph, this maps back to requesting query
    if not last_run_status.success:
        return state
    state = scrape_data(state=state)
    last_run_status = state.last_execution_result
    # parsing failed finding schema-related valid json. Attempts returning
    if not last_run_status:
        pass
    # no pagination, so we just return the result from the 1st page
    if not state.pagination_strategy.pagination:
        return state
    # expect individual pagination elements to click
    for pg in state.pagination_strategy.pagination:
        pass
    execution_result = ExecutionResult(
        success=True,
        description="Data succesfully parsed and returned"
    )
    state.task_done = True
    state.last_execution_result = execution_result
    return state

if __name__ == "__main__":
    import json
    from pydantic import TypeAdapter
    import dspy
    query = "given this url https://medrecruit.medworld.com/jobs/list?location=New+South+Wales&page=1&locationName=New+South+Wales, extract the list of job informations such as position, location, employment type, pay, and date information. Grab the data from page 1 to 3."
    # query = "given this url https://www.azsoccerassociation.org/member-clubs/, extract the list of team names, their club website and the logo image links"
    result = start_workflow(query)
    result_dict = dict(
        query=query,
        intent=result.current_goal.intent,
        schema=schema_builder(result.current_goal.schema).model_json_schema(mode="serialization"),
        processed_data=result.processed_data,
        unvalidated_data=result.unvalidated_data
    )
    dspy.inspect_history(10)
    for key in result_dict:
        print(key, type(result_dict[key]))
    result_json = json.dumps(result_dict, indent=2)
    with open('final_result_medrecruit.json', "w") as f:
        f.write(result_json)