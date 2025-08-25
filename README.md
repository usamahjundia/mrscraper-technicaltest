# MrScraper technical test

I didn't manage to finish anything in time. I wasted too much time early into the project so that's 100% on me. So far the solution is as follows:
- A simple command line, enter a query, enter a path, wait and if nothing breaks the result is written to a file
- Very simple flow of parse user intent -> naviate to site -> retrieve html -> clean -> determine the layout -> use parsed CSS selector to scrape the page
- No pagination handling, no navigation handling

You can read the [writeup](WRITEUP.md) if you want, it contains my writeup of how i approached this problem, albeit very poorly.

I have included recording of how my current solution works (when it works). It's a very rough outline and need further iteration.

To set this up, you only have to do 2 things:

1. Create a .env and populate it. Use an openai-compatible api. I confirmed openrouter endpoints and llama.cpp server endpoints works
2. Run `uv sync`

Then just run
```
uv run main.py -q <YOUR QUERY> -o <OUTPUT FILE PATH>
```