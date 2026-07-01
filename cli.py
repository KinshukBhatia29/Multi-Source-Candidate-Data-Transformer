import os
import sys
import json
import argparse
from src.extractors import extract_directory
from src.merger import merge_candidates
from src.projector import project_profile
from src.models import ProjectorConfig

def main():
    parser = argparse.ArgumentParser(description="Multi-Source Candidate Data Transformer CLI (Python version)")
    parser.add_name = parser.add_argument
    
    parser.add_name('--inputs', type=str, default='./sample_inputs', help='Path to raw input files directory')
    parser.add_name('--config', type=str, default=None, help='Path to custom projector JSON config file')
    parser.add_name('--output', type=str, default='output.json', help='Path to save output JSON file (default: output.json)')
    
    args = parser.parse_args()
    
    inputs_dir = args.inputs
    config_path = args.config
    output_path = args.output
    
    if not os.path.exists(inputs_dir):
        print(f"Error: Inputs directory '{inputs_dir}' does not exist.")
        sys.exit(1)
        
    print(f"[Ingestion] Ingesting candidate sources from directory: {inputs_dir}...")
    raw_candidates = extract_directory(inputs_dir)
    print(f"[Ingestion] Found and parsed {len(raw_candidates)} raw profile instances across files.")
    
    if not raw_candidates:
        print("[Ingestion Warning] No source profiles found in inputs directory.")
        sys.exit(0)
        
    # Deduplicate and merge candidates
    print("[Pipeline] Running candidate identity resolution and merge engine...")
    merged_profiles = merge_candidates(raw_candidates)
    print(f"[Pipeline] Consolidated candidates down to {len(merged_profiles)} canonical profiles.")
    
    final_output = []
    
    if config_path:
        if not os.path.exists(config_path):
            print(f"Error: Custom config file '{config_path}' does not exist.")
            sys.exit(1)
            
        print(f"[Projector] Applying custom projection config from: {config_path}...")
        try:
            with open(config_path, 'r', encoding='utf-8') as cf:
                config_data = json.load(cf)
            
            # Validate config against ProjectorConfig Pydantic model
            config = ProjectorConfig(**config_data)
            
            for profile in merged_profiles:
                try:
                    projected = project_profile(profile, config)
                    final_output.append(projected)
                except Exception as ex:
                    print(f"[Projector Error] Projection failed for candidate: {ex}")
            print(f"[Projector] Projected and validated {len(final_output)} candidates.")
        except Exception as e:
            print(f"[Projector Error] Failed to parse or execute custom config: {e}")
            sys.exit(1)
    else:
        # Default: output raw Canonical Profiles
        final_output = [p.model_dump() for p in merged_profiles]
        
    output_str = json.dumps(final_output, indent=2)
    
    if output_path:
        out_dir = os.path.dirname(os.path.abspath(output_path))
        os.makedirs(out_dir, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as out_file:
            out_file.write(output_str)
        print(f"[Success] Written output profiles to: {output_path}")
    else:
        print("\n--- Output JSON ---\n")
        print(output_str)
        print("\n-------------------\n")

if __name__ == "__main__":
    main()
