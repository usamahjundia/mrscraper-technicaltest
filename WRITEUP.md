# Problem

## Introduction

In today's rapidly evolving technological landscape, AI plays a significant role in enhancing web scraping techniques. From solving complex scraping challenges to handling unstructured data and summarizing extracted content, AI tools such as ChatGPT or DeepSeek can provide innovative solutions.

This test will help us evaluate your web scraping skills, your ability to integrate AI effectively, and your overall problem-solving capabilities.

## Task Description

Your challenge is to create an API that allows chatting with an AI about scraping a site. Example URL: https://medrecruit.medworld.com/jobs/list?location=New+South+Wales\&page=1

Example chat:

1\. From the URL, crawl the pages to get all job post details.

2\. From the URL, get the role, location, and pay of jobs from page 1 until 3\.

The solution design needs to be general enough to accommodate these scenarios as well: 1\. Link: https://www.azsoccerassociation.org/member-clubs/ Chat: Find emails and phone number of each club 2\. Link: https://support.hp.com/us-en/drivers/printers Chat: Find all printer driver details through the pages

Bonus points if your submission already supports these scenarios. It is recommended to develop the solution using MCP approach utilizing Zendriver as the browser driver, but you are free to use other approaches with clear reasoning.

## Requirements:

1\. Core Requirements (Mandatory):

🌕 Use Python.

🌕 Use AI to get the data from the page.

🌕 Result of the API must be returned in JSON format.

{

“text”: “….”, // reply text from the AI

“results”: \[…\], // scraping results,

\<other field such as session ID or others\>

}

🌕 Scrape data across pagination and nested pages.

🌕 It’s an AI chat so it must have sessions. (It must be able to reply to the latest results). For example: after hitting the API with: get the role, location, and pay of jobs from page 1 until 3, you can hit the API with another prompt such as: Filter data that have pay higher than $2,000 per day only.

🌕 If any field does not have a value, return '-'.

## Submission Guidelines:

1\. Push your completed code to a public GitHub repository.

2\. Share the repository link by replying-all to this email within one week of receiving it.

3\. Ensure the API is well-documented in a README file, including instructions for running the project.

## Interview Details:

● Will be considered after the submission

We look forward to seeing your approach to solving this challenge. If you have any questions or clarifications, feel free to reach out.

Best of luck, and we are excited to discuss your solution further\!

# END RESULT

I didn't manage to finish anything in time. I wasted too much time early into the project so that's 100% on me. So far the solution is as follows:
- A simple command line, enter a query, enter a path, wait and if nothing breaks the result is written to a file
- Very simple flow of parse user intent -> naviate to site -> retrieve html -> clean -> determine the layout -> use parsed CSS selector to scrape the page
- No pagination handling, no navigation handling, no sessions too, naturally

Hindsights:
- I did try to find MCPs I can use early on but i decided not to because i couldnt quite find one that fits my needs, i found [this](https://github.com/hyperbrowserai/mcp) the very moment i realized i never really looked more while writing this very line at 11:28 25/8/2025 so that's also on me
- I initially attempted to use a local LM for this (qwen3-4b) and kinda forgot i was using local lm until i realized it's not good enough, at least the way im breaking down the problem right now. Wasted so much time tuning things to work but in the end i realized i should just used openrouter, that's also on me
- Wasted too much time researching the browser-use code to figure out how can i extract annotated screenshots before realizing i havent event mapped what do i want to do with them, so i returned to just using the HTML.

# Writeup

## Approach

My approach is very simple. After parsing the URL, an intent, and a schema, navigate to the URL then retrieve the html content after it's rendered, then parse CSS Selectors from it. The problem became how best to preprocess the HTML and to parse this HTML, possibly making alterations to it, before retrieving the CSS selectors and using it to scrape the data.

At the same time, paginations can be processed too and handled in an easy workflow as the action space of scraping is not that wide. 

## Solution design / Reasoning

The flow of the application will be as follows:

1. User gives a query, containing a link and expresses a certain intent regarding data collection  
2. A URL, an intent, and possibly a schema (only if explicitly provided) will be extracted from the query  
3. The website will be opened and examined to find relevant elements based on intent and schema. The result will also propose another schema if a more suitable schema is found. It will take note of things like links when it can't find data but finds a strong lead that possibly links to the data. After making the first observation, determine:  
* Pagination strategy (∞ scroll, click buttons)  
* Can a schema be inferred if it’s unavailable, or be updated  
* If a valid data element is found, or just possible leads  
4. Then we do planning. I say planning, but most likely i will just describe each steps in a workflow, then create a graph and use the findings to initiate the graph state. It could probably just be a sequence of function calls (not tools\!) with early exit and retries for a “cheap” graph. I surmise we will have the following steps (not in any order):  
   * Navigate to a link and grab page state. Ideally this handles nonsense like those annoying overlays or cookie requests or something.  
   * Extract the content of a page, whether the goal is just to grab links to see if there’s data or the goal is to find the data elements and extract them  
   * Handle pagination if it exists  
   * The done step which basically just ends the workflow and return the data

## Parsing User Query

There are 3 main informations to be extracted from user query:

1. The URL  
2. The intent; high level definition of user’s end goal in terms of what data they want  
3. The schema; users might already have an idea of what they want  
4. Clues; I can’t quite break this down, but i think sometimes you can have certain info, like maybe the elements are in a link and you’re asked to navigate them individually and grab the information. Or maybe the user knows there’s pagination and specifically tells you what they want (scroll down X times, grab from N first pages, etc)

I will keep it simple first so I will only extract 1-3 for now.

Parsing it is quite simple, I just need to define a quick DSPy signature for the task and the structured output definition for all outputs. 

## Understanding page layout

I have zero idea about browser automation beyond very simple selenium use cases. My immediate idea is to somehow extract CSS Selectors, verify if it’s legitimate, then directly scrape it off the HTML we can get after navigating to a site. I immediately drafted a quick definition, simply grabbing the HTML, passing it to an LLM, and asking it to grab the CSS selectors. There is 1 big problem, however:

HTML elements are huge, and sometimes they consist of multiple layered structure ideal for styling, yet semantically useless, except if it’s logically containing semantically relevant elements together. I have very limited knowledge of optimizing a DOM Tree, but I know that we can safely delete some elements from the HTML tree that are guaranteed to be useless. But that alone is not enough since we need to chunk it if it doesn’t fit the LM context window. Chunking needs to take into account the full hierarchy of elements so the then-generated CSS selector is highly accurate.

I managed to find several good chunker implementations that might be great for the use case:

- [KLGR123/html\_chunking](https://github.com/KLGR123/html_chunking)  
- [carlosplanchon/betterhtmlchunking](https://github.com/carlosplanchon/betterhtmlchunking)

I also found out about [browser-use](https://github.com/browser-use/browser-use) from looking at the comment sections of a Manus demo, it turns out it’s possible to make use of Chrome DevTools to inject certain properties to certain kinds of elements (in their case, interactable), highlight them, and give them numbered labels. 

We can pass this to a VLM to understand the image then pick which element to click / explore. I have zero knowledge about DevTools though, and will consider this last. 

I believe the HTML will never lie / hide anything from us after it got rendered. Case on point: the soccer club example has the relevant element (club names) hidden behind a dropdown, but directly visible through HTML. 

I’d imagine VLMs would be much better to find paginations, or we can use something like an A11y to find all interactable elements, list them, give them ID, then generate a filtered HTML that contains ONLY the list of interactable elements, probably with some surrounding elements, with their ID.  This can be passed to an LM to find relevant pagination. Sadly i cant quite find an easy way to generate an A11y tree in time.

This step should output:

- Valid CSS selector for:  
  - Parent container with all the data  
  - Child elements whose text / attribute has the info we’re looking for. Most will be text, maybe only select few elements like URL needs an attribute search.  
- OR, if no data is found, but valid leads are found:  
  - List of possible leads (prioritizing URL)  
- If there is a schema we can infer from the data if it is not already proposed, or there’s an update we can make to the schema 
 

## Graph / workflow

I understand graphs / workflows are too rigid and probably hard to maintain, but they are reliable and predictable. We define our nodes as follows:

**NavigateURL**  
Description: Navigate to a URL and retrieve the html content (and optionally later on, other informations like DOM snapshots or screenshots)  
Inputs: URL  
Outputs: HTML and (optionally) other outputs

**HandlePagination**  
Description: Handle pagination request based on a specified strategy  
Inputs: The pagination strategy details  
Outputs: HTML and (optionally) other outputs

**ParseLayout**  
Description: Parse the layout of the page. Ideally this gets called after URL navigation or pagination handling. Need to have a mechanism in place for handling dynamically populated items that does not change pages.   
Inputs: The HTML  
Outputs: 

- Does any element contain data?   
- Do they contain leads to data instead?  
- A newly proposed schema if exists  
- CSS Selector to the container and each property in the schema

**ScrapeData**  
Description: In the current page, given a layout information and the html, scrape the data  
Inputs: Page HTML content, Layout Info, Schema to validate  
Outputs:

- List of parsed data, validated using the schema  
- List of raw data, valid JSON but unvalidated

**ParseUserQuery**  
Description: Understand the user’s parsing intent from the query  
Inputs: User’s query  
Outputs:

- URL to visit  
- User’s intent with context  
- Schema

## The Intent parser

It is straightforward. Given a user’s query, we want to parse the URL, the intent, and the schema if provided. We can define a schema as a list of property dictionaries, consisting of the key name, the data type (this can be made NON STRICT later on), and the indicator whether the property should be a list or just single value. A property can be another object but for now let’s assume a flat dictionary.

I will be defining my LLM workflow using DSPy for simplicity. 

## Implementing the layout parsing

Layout parsing has a simple approach. HTML, or whatever equivalent / better representation of it, goes in, then data element and pagination information comes out. My idea is to grab the CSS selector by feeding an LLM chunks of HTML. The idea is to provide the LLM with the parsing intent and the schema if it’s available, then have it generate:

- Schema proposal, If it finds a better structure for the data.   
- Data element information, containing:  
  - Css selector of a parent element  
  - Child elements, containing:  
    - key: which key in the schema does this element correspond to  
    - Css selector: relative to the parent element  
    - attribute\_key: optional, if the information is in an attribute like links or image sources  
- Pagination Information, which i havent detailed

The problem: chunking. Generating CSS selectors mean tags hierarchy must be kept. The two implementations I found above handled just that. I also did manual cleanup beforehand to remove non-important elements for the intent of parsing, like `svg`, `meta`, the entirety of `head`, and many more, to slim down the DOM tree. I chose the library which preserve the most hierarchy, but `betterhtmlchunking` interestingly enough has a method to group together potential semantic groups. When tested on the medrecruit though it separates the jobcards into two, one containing the job grade and the save job button, one containing the rest. 

I know eventually I will have to handle when the chunking separates the logical elements of a single data point, but for now my goal is to create a working pipeline that can be tuned later. It will definitely start from reading how `betterhtmlchunking` makes this segmentation but that is for later.

Frustratingly, It’s a tough job for an LLM to correctly parse the full CSS selector trace. I have two choices here:

1. Set up a simple generate \-\> check \-\> feedback \-\> regenerate loop. After generating a CSS selector, i run a quick check using bs4 to parse the html and give a summary of whether the parent (element) is found and whether the children (elements) are found, then give back the LLM to try to find better selectors. I will also need to do a static check to ensure the selectors are correctly formatted. I can probably use xpath that can do a better explicit job of locating an element here.  
2. Invest more time figuring out how do I encode **EVERY** element’s full trace from the **ROOT** html node. I think this is something I can do using hashes. I worry so much about the possibility of collision but fingers crossed it’s most likely there ain’t enough elements to even collide. The biggest problem here is the semantic information trace is more than likely to be important. But we don’t have resources to confirm this when compressing our HTML. We can use something like inverse document frequency to identify which tags are “rare” but rare does not mean semantically important. 

2nd choice seems interesting but since there's still a chance it will fail anyways, i will default to the 1st option. 

## Pagination

Originally I wanted to give up on pagination as the deadline is pretty near and I’m still nowhere, but here’s an idea i want to write down before i forget on the off chance i can make time to do this.

A11y should be the key, but i have no idea, as of now, how to generate it using zendriver. I feel like i should invest earlier time into learning about the CDP and how to access it fron zendriver and retrieve things like the the Accessibility tree.

Pagination should be totally doable too with vision but i cant get it to work in time.

The last is to divide pagination into 3 kinds:

1. Visible buttons  
2. Scrolling based  
3. Combination of both

Since im parsing the HTML anyways, i will handle the pagination using parsing by telling it to look at obvious pagination elements like the `< 1 2 3 4 … n >` sandwich or `see more…` buttons. I will prioritize getting the data first before handling the pagination though

## Some unfinished explorations

Originally I thought of using a VLM to parse the page, it would be the most economical and the most straightforward. Visual structure of websites should be optimized for human use and should be understandable by a VLM, much so one trained on human-centric tasks like layout parsing. Browser-use did it, manus also did it. The way browser-use did it was finding a bunch of interesting elements e.g “interactable” elements based on some heuristics and then passing it as variable to an injected script that will then inject a specific attribute and styling around said elements that will get rendered as a bounding box \+ label. It results in something like this:  
![alt text](images/browser-use.png)
Not my picture, taken from browser-use demo videos

We can ask a VLM and grab the interesting element number to interact with / do some DOM tree expansion but i havent had a chance to think deeply about this approach. I have been examining the code and found out that it requires dealing with the CDP a bit, and that’s way too far from my current understanding.

# Actual Implementation

## Anticipated cases and strategies to handle them

### Ideal case: User specified the correct URL, a schema, and it is found from the website immediately without needing to navigate to other URL containing the actual details

I handled this case and implemented it and validated it. Some notes of failures that needs tuning will be mentioned

### User did not specify a schema
I handled this case, the LM will propose a schema, but i haven't validated it is valid nor do i have a good mechanism to compare schema that ideally does NOT have to call an LM

### User specified a schema, but LM finds nothing
For example printer case, where each result lies behind individual links. I didn't handle this case, but i'd imagine it's possible by tweaking the layout parsing logic to also find possible "leads" and explore them one by one.

## Intent Parser

This is straightforward and it’s been detailed above. The following expresses the entire task:
```python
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
```

## Layout parsing
I implemented it based on this workflow

The real implementation skipped handling some situations so it's not real-world ready, but it works for general, non-edge cases

![alt text](images/layout_parsing_workflow.png)

It can be highly stochastic depending on the LM used. I will try recording some video to show when it succeed and when it fails. 

Anyhow, the crux of evrything here is to find the suitable CSS Selector. Check at the following:

```python
class ChildDataElement(BaseModel):
    description: str
    relative_css_selector: str = Field(
        description="valid relative css selector to the value-containing element, carefully traversed step by step from the parent element"
    )
    attr_key: str | None = Field(
        default=None,
        description="attribute name if the value is contained in an attribute and not the text field, otherwise leave it empty"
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
    css_selector: str = Field(
        description="css selector to the parent element."
    )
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

class FindDataElementAndPagination(dspy.Signature):
    """
    Attempt to find the data-containing element in an html text chunk, based on its relevance to the intent. 
    Avoid using positional numberings, the css selectors must be general.
    The element should contain all of the data in the schema for one data point.
    Additionally, find relevant pagination elements.
    """

    intent: str = dspy.InputField()
    json_schema: str = dspy.InputField()
    hint: str | None = dspy.InputField(default=None, desc="Optional hint from previous execution to guide you to generate a better result.")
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
```

Im using a non-reasoning LM, so i explicitly asked it to output reasoning to "prime" the generation that follows. The task is simple:
- Based on the HTML, check if a group of elements have semantic significance for the schema or intent (fallback if schema isnt specified)
- propose a schema. This schema will be used to generate the resulting data
- data_element: the high level container element encompassing a single data point
- pagination: pagination information

data element consists of a CSS selector and its children. Each with their own CSS selectors. Whenever something happens, it's always the CSS selector breaking for reason like:
1. It's not even valid, hallucinated
2. It is valid but it finds nothing
3. It messed up generating the final CSS selector even though it succesfully traced the entire path from the parent element
4. CSS selector is too generic, it finds more than what is needed
5. CSS selector is too specific, like generating selectors that uses child index

And this differs between LLMs, meaning my workflow is still too generic / not contextually tightened enough to limit their creativity in generating answers. But the flow works okay for now.

I think there is some way we can tune the DOM to give more context, like giving certain elements unique IDs or maybe letting the LM look at a better rendered tree and step by step determine the elements.

The current validation method ensures validity by simply seeing if everything is good (based on wheter the selector finds and element if it exists), then generate a hint using a rule-based hint generation to give a clue what is already correct and what is missing. Maybe i could note if a selector can be too generic but that requires a better validation method.

## Actual data parsing

Well this is not different from the usual. We alredy have the parent selector and children selectors so from this point on it's just usual bs4 scraping.

## Graph Workflwos

I didnt end up manage to implement this, so it's just a bunch of sequenced tasks for now.

# Case study

## Footbal clubs: inconsistent structure

When parsing footbal clubs, i noticed a funny result: a lot of clubs have `null` names except for the first few clubs
Here is the resulting log of the css selectors it found:
```
CSS Selectors:
 - parent: .ghostkit-grid .ghostkit-col-2 figure
 - children:
   - club_name: figcaption > strong > a
   - website: a
   - logo_url: a > img
```
Now lets take a look at the website, and see the first few clubs
![alt text](images/image.png)
Then see the last few clubs
![alt text](images/image-1.png)

There is somehow a slight difference. I used the assumption that all data will have the same containers, and that held up. But the child elements actually differ. I should tweak the validation to see if there's inconsistencies, because right now i check only 1 parent. Then for said inconsistencies, I should grab the selector, the two differing components, and use it to generate the hint.

## Medrecruit: 
If we look at individual job cards:
![alt text](images/image-2.png)

We can see that the location part has a city and region listed. The location information is extracted as:
![alt text](images/image-3.png)

meaning the other part is discarded. That means the selector generated didnt take into account that the full text is spread between separate elements. How to solve this?

![alt text](images/image-4.png)

It is separated into 3 parts: city, state and country. The schema proposer should've caught that and instead proposed to separate this, meaning some tweaking is needed to handle the case where an element in the schema is actually consisting of multiple parts in the HTML but i don't know yet how this can be fixed.

## Tokopedia: no semantic class naming at all

Tokopedia's HTMl structure proves challenging as they have basically no semantics at all in their naming, and some classes break BS4 css selectors as they contain characters that are part of css selector syntax, making parsing fail even though it finds the correct element.

![alt text](images/image-5.png)

![alt text](images/image-6.png)

Meaning i shouldve read more about CSS selectors and implement a rule based system to filter or handle them.


## Experiments log

I use this to track my thought and process, fully ignore this. You can read if you want but it’s messy as its for my own consumption

- Parsing user intent and schema from query, doable. If schema not provided probably identify from the data 
- Used zendriver to navigate and download HTMLs, had to implement a wait-for-render logic. Used a js script evaluation, idk if good idea but it works, fix later if have time  
- Scripting to clean HTML from useless things like SEO, styling and scripts. Should be good enough to start experimenting with planning logic. I’d rather not touch the DOM tree this early   
- Problem: HTML can be too big. Even if it fits within qwen3-4b’s 32768 context window, directly asking an LM to parse the whole thing will suffer from lost-in-the-middle errors, need a better way. Idea: chunk the HTML, then try to find the CSS selectors for each data in our schema. Then merge  
- Implemented html chunking, preserve the previous levels of elements so generated css selectors is accurate. Don’t know yet if it hallucinates the selectors  
- Attempted markdown parsing, it again suffers from lost-in-the-middle. Can’t seem to grab all the data in one go. How? Maybe chunking again..  
- Attempted a smart parsing logic to grab only the relevant element form markdown to reduce the noise.   
- It doesnt work, back to CSS selectors. At this point im thinking it’s the language model that is too weak but let’s iron that out later. It might just be that the language model is not that good at handling long context (website)   
- Switching to Qwen3:8b does it, still a bit rough in the edges but a couple of postprocessing and validation should be able to do it![][image4]![][image5]  
- Going towards manual planning with a set of tools provided for each action plan, including retrieving outputs. I realized i will need a stateful planning so I think i need langgraph. More complexity, I’m now more and more unsure if i can finish this in time. There is so much to learn  
- Experimenting with creating the set of tools and manually setting up a workflow for each example to make sure the tool works and are flexible enough. Each tool will return a state, just like langgraph. Not gonna bother with session level state management on the API side for now  
- Went back to extracting selectors bc i forgot to handle values in attributes like href or src, revamped extraction approach, kinda gave up and bought some openrouter credit, local llm is too much headache for now as i wasted 3-4 days working around its limitations. Validating the prompt \-\> html \-\> json data naive pipeline hopefully for the last time  
- I kept going back to CSS selectors extraction, the LLM does not seem to want to extract the valid CSS selector. Trying Xpath out of desperation, maybe CSS selector is too abstract, if this doesnt work, i will do manual validation by using the selector after it was grabbed, attempt finding information, see if it’s valid, then provide feedback to re-generate a valid selector.  
- Feels digusting to end up relying on a large model (GPT-OSS-120B) but what’s done is done, at least i get confirmation that my flow makes sense, i just need to optimize each step’s outputs and work on the orchestration now  
  ![][image6]  
- The flow works but it’s disgustingly slow, cant imagine having to parse multiple pages for cases when the data collection requires visiting multiple links from a list like in the HP printers case, we need vision based but maybe later, cant figure out how to locate the element based on vision only, cant put boxes around just any divs like in browser use agents use case to locate buttons / interactable elements. For now im gonna assume a uniform case. Will definitely fall apart if it involves scenario like in the football members case if details from each website is requested as well
