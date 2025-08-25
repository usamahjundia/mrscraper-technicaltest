#!/usr/bin/env python3
"""
Script boilerplate with argument parser for query and JSON output.
"""

import argparse
import json
import sys
from pathlib import Path
from scraper.utils import schema_builder
from scraper.workflow import start_workflow


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Process a query and write results to a JSON file.",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "-q", "--query",
        type=str,
        required=True,
        help="Query string to process"
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        required=True,
        help="Output path for the JSON file"
    )
    
    return parser.parse_args()


def main():
    """Main function."""
    args = parse_arguments()
    
    # Extract arguments
    query = args.query
    output_path = Path(args.output)
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    output_state = start_workflow(query)
    
    # Example result data - replace with your actual processing
    result_dict = dict(
        query=query,
        intent=output_state.current_goal.intent,
        schema=schema_builder(output_state.current_goal.schema).model_json_schema(mode="validation"),
        processed_data=output_state.processed_data,
        unvalidated_data=output_state.unvalidated_data
    )
    result_json = json.dumps(result_dict, indent=2, ensure_ascii=False)
    
    # Write JSON output
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(result_json)
        print(f"Results successfully written to {output_path}")
    except IOError as e:
        print(f"Error writing to file {output_path}: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()