"""
Analyze token count changes before and after translation
Compare using multiple different tokenizers (with parallel processing)
"""
import os
import json
import hashlib
import warnings
import logging
from typing import Dict, List, Any
from dataclasses import dataclass, field
from tqdm import tqdm
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from multiprocessing import cpu_count
import threading
from pathlib import Path

# Suppress transformers sequence length warnings (must be set before importing transformers)
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["TOKENIZERS_PARALLELISM"] = "false"  # Avoid tokenizers warnings
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("transformers.tokenization_utils_base").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", message="Token indices sequence length is longer")
warnings.filterwarnings("ignore", category=UserWarning, module="transformers")

# Set Hugging Face mirror (for faster access in China)
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

# Default cache directory
DEFAULT_CACHE_DIR = "/data1/zz/py_analysis/.tokenizer_cache"

# Default output directory
DEFAULT_OUTPUT_DIR = "/data1/zz/py_analysis/token_analysis_results"


@dataclass
class TokenStats:
    """Statistics for a single tokenizer"""
    name: str
    original_tokens: List[int] = field(default_factory=list)
    translated_tokens: List[int] = field(default_factory=list)
    
    @property
    def total_original(self) -> int:
        return sum(self.original_tokens)
    
    @property
    def total_translated(self) -> int:
        return sum(self.translated_tokens)
    
    @property
    def reduction_ratio(self) -> float:
        if self.total_original == 0:
            return 0
        return 1 - (self.total_translated / self.total_original)
    
    @property
    def avg_original(self) -> float:
        return self.total_original / len(self.original_tokens) if self.original_tokens else 0
    
    @property
    def avg_translated(self) -> float:
        return self.total_translated / len(self.translated_tokens) if self.translated_tokens else 0


# ============== Tokenizer Config ==============

# HuggingFace tokenizers
# Note: Removed models requiring authorization (Llama-2, Llama-3, StarCoder)
# and models with compatibility issues (Replit, CodeGen25, Qwen, Yi-Coder)
HF_TOKENIZERS = {
    # GPT-2 series
    "gpt2": "gpt2",
    
    # CodeLlama / WizardCoder / DeepSeek-Coder (no authorization needed)
    "CodeLlama-7b": "codellama/CodeLlama-7b-hf",
    "CodeLlama-13b": "codellama/CodeLlama-13b-hf",
    "WizardCoder-15B": "WizardLMTeam/WizardCoder-15B-V1.0",
    "DeepSeek-Coder-6.7B": "deepseek-ai/deepseek-coder-6.7b-base",
    "DeepSeek-Coder-V2": "deepseek-ai/DeepSeek-Coder-V2-Lite-Base",
    
    # StarCoder series / SantaCoder (StarCoder2 does not require authorization)
    "SantaCoder": "bigcode/santacoder",
    "StarCoder2-3B": "bigcode/starcoder2-3b",
    "StarCoder2-7B": "bigcode/starcoder2-7b",
    # "Replit-code-v1-3b": "replit/replit-code-v1-3b",  # Removed: ReplitLMTokenizer missing vocab_size attribute
    
    # CodeGen series
    "CodeGen-350M": "Salesforce/codegen-350M-mono",
    "CodeGen2-1B": "Salesforce/codegen2-1B",
    # "CodeGen25-7B": "Salesforce/codegen25-7b-mono",  # Removed: add_special_tokens method conflict
    
    # CodeT5 series
    # Note: codet5p-220m/770m share the same tokenizer as codet5-base (RobertaTokenizer, 32100 vocab)
    # codet5p-2b and above use a different tokenizer (CodeGenTokenizer, 50257 vocab)
    "CodeT5-base": "Salesforce/codet5-base",
    "CodeT5+-2B": "Salesforce/codet5p-2b",
    
    # Other code models
    "CodeBERT": "microsoft/codebert-base",
    # "Yi-Coder-9B": "01-ai/Yi-Coder-9B",  # Removed: frequently rate-limited
    
    # === New large-vocab models ===
    "Llama-3-8B": "unsloth/llama-3-8b",              # 128k vocab, community version
    "Qwen2.5-Coder-7B": "Qwen/Qwen2.5-Coder-7B",    # 151k vocab, code-oriented
    "Gemma-2-9B": "google/gemma-2-9b",               # 256k vocab, requires authorization
}

# OpenAI tiktoken tokenizers
TIKTOKEN_ENCODINGS = {
    "GPT-2": "gpt2",
    "Codex": "p50k_base",      # Codex uses p50k_base
    "GPT-3.5": "cl100k_base",  # GPT-3.5-turbo, GPT-4
    "GPT-4": "cl100k_base",
    "GPT-4o": "o200k_base",    # GPT-4o uses the new encoding
    "GPT-5": "o200k_harmony",  # GPT-5 encoding (201k tokens)
}


def load_special_tokens(path: str = "/data1/zz/new_terminals_py.json") -> List[str]:
    """Load special token list"""
    with open(path, 'r') as f:
        return json.load(f)


class TiktokenWrapper:
    """Wrap tiktoken to match the HF tokenizer interface"""
    def __init__(self, encoding_name: str, special_tokens: List[str] = None, 
                 simulate_special_tokens: bool = False):
        import tiktoken
        import re
        self.encoding = tiktoken.get_encoding(encoding_name)
        self.special_tokens = special_tokens or []
        self.simulate_special_tokens = simulate_special_tokens
        
        # Build regex pattern to match special tokens
        if self.special_tokens and self.simulate_special_tokens:
            # Sort by length descending to match longer tokens first
            sorted_tokens = sorted(self.special_tokens, key=len, reverse=True)
            # Escape special characters
            escaped = [re.escape(t) for t in sorted_tokens]
            self.special_pattern = re.compile('(' + '|'.join(escaped) + ')')
        else:
            self.special_pattern = None
        
    def encode(self, text: str, add_special_tokens: bool = False) -> List[int]:
        if self.special_pattern and self.simulate_special_tokens:
            # Simulation mode: manually handle special tokens
            # 1. Split text using regex, preserving special tokens
            parts = self.special_pattern.split(text)
            
            total_tokens = []
            special_token_id = 100000  # Assumed special token ID
            
            for part in parts:
                if not part:
                    continue
                if part in self.special_tokens:
                    # Special token counts as 1 token
                    total_tokens.append(special_token_id)
                    special_token_id += 1
                else:
                    # Normal text encoded by tiktoken
                    total_tokens.extend(self.encoding.encode(part, allowed_special="all"))
            
            return total_tokens
        else:
            # Native mode
            return self.encoding.encode(text, allowed_special="all")
    
    def __repr__(self):
        mode = "simulate" if self.simulate_special_tokens else "native"
        return f"TiktokenWrapper({self.encoding.name}, {mode})"


def get_special_tokens_hash(special_tokens: List[str]) -> str:
    """Compute hash of the special token list to validate cache"""
    if not special_tokens:
        return "no_special_tokens"
    content = json.dumps(sorted(special_tokens), ensure_ascii=False)
    return hashlib.md5(content.encode()).hexdigest()[:12]


def get_cache_path(cache_dir: str, name: str, special_tokens_hash: str) -> Path:
    """Get the cache path for a tokenizer"""
    return Path(cache_dir) / f"{name}_{special_tokens_hash}"


def load_all_tokenizers(add_special_tokens: bool = True, 
                        special_tokens_path: str = None,
                        selected_tokenizers: List[str] = None,
                        simulate_tiktoken: bool = False,
                        cache_dir: str = None,
                        force_reload: bool = False) -> Dict[str, Any]:
    """Load all tokenizers
    
    Args:
        add_special_tokens: Whether to add special tokens
        special_tokens_path: Path to the special tokens file
        selected_tokenizers: List of tokenizer names to load
        simulate_tiktoken: If True, tiktoken will simulate special token handling (each counts as 1 token)
        cache_dir: Cache directory path, defaults to .tokenizer_cache
        force_reload: Force re-download, ignoring cache
    """
    # Suppress warnings again before importing transformers
    import transformers
    transformers.logging.set_verbosity_error()
    
    from transformers import AutoTokenizer
    import tiktoken
    
    # Set cache directory
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    print(f"Cache directory: {cache_dir}")
    
    # Load special tokens
    special_tokens = []
    if add_special_tokens:
        tokens_path = special_tokens_path or "/data1/zz/new_terminals_py.json"
        try:
            special_tokens = load_special_tokens(tokens_path)
            print(f"Loaded {len(special_tokens)} special tokens")
        except Exception as e:
            print(f"Failed to load special tokens: {e}")
    
    # Compute special token hash (for cache validation)
    special_hash = get_special_tokens_hash(special_tokens)
    print(f"Special token hash: {special_hash}")
    
    tokenizers = {}
    
    # Filter tokenizers to load
    hf_to_load = HF_TOKENIZERS
    tiktoken_to_load = TIKTOKEN_ENCODINGS
    
    if selected_tokenizers:
        hf_to_load = {k: v for k, v in HF_TOKENIZERS.items() if k in selected_tokenizers}
        tiktoken_to_load = {k: v for k, v in TIKTOKEN_ENCODINGS.items() if k in selected_tokenizers}
    
    # Load HuggingFace tokenizers
    print("\nLoading HuggingFace tokenizers...")
    for name, model_id in hf_to_load.items():
        try:
            cached_path = get_cache_path(cache_dir, name, special_hash)
            
            # Check for valid cache
            if not force_reload and cached_path.exists():
                print(f"  Loading {name} (from cache: {cached_path.name})...")
                tokenizer = AutoTokenizer.from_pretrained(str(cached_path), trust_remote_code=True)
                tokenizers[name] = tokenizer
                print(f"    Loaded from cache successfully")
            else:
                # Download from network
                print(f"  Loading {name} ({model_id})...")
                tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
                
                if special_tokens:
                    num_added = tokenizer.add_tokens(special_tokens, special_tokens=True)
                    print(f"    Added {num_added} special tokens")
                
                # Save to cache
                tokenizer.save_pretrained(str(cached_path))
                print(f"    Saved to cache: {cached_path.name}")
                
                tokenizers[name] = tokenizer
        except Exception as e:
            print(f"    Failed: {e}")
    
    # Load tiktoken tokenizers (OpenAI)
    print("\nLoading OpenAI tiktoken tokenizers...")
    for name, encoding in tiktoken_to_load.items():
        try:
            mode_str = "simulate special tokens" if simulate_tiktoken else "native mode"
            print(f"  Loading {name} ({encoding}) [{mode_str}]...")
            tokenizers[name] = TiktokenWrapper(encoding, special_tokens, simulate_tiktoken)
        except Exception as e:
            print(f"    Failed: {e}")
    
    print(f"\nSuccessfully loaded {len(tokenizers)} tokenizers")
    return tokenizers


def count_tokens(text: str, tokenizer) -> int:
    """Count the number of tokens in text"""
    try:
        return len(tokenizer.encode(text, add_special_tokens=False))
    except:
        return 0


# ============== Data Loading ==============

def iter_data(input_path: str, max_samples: int = None,
              original_col: str = 'original', 
              translated_col: str = 'translated',
              chunk_size: int = 50000):
    """Stream-iterate data, supports jsonl and parquet formats (memory-friendly)
    
    Args:
        input_path: Input file path (.jsonl or .parquet)
        max_samples: Maximum number of samples
        original_col: Original code column name (default: 'original')
        translated_col: Translated code column name (default: 'translated')
        chunk_size: Parquet chunk read size (default: 50000)
    
    Yields:
        Dict: Dictionary containing 'original' and 'translated' fields
    """
    input_path = Path(input_path)
    suffix = input_path.suffix.lower()
    
    count = 0
    
    if suffix == '.parquet':
        # Read parquet file in chunks
        import pyarrow.parquet as pq
        parquet_file = pq.ParquetFile(input_path)
        
        # Check if columns exist
        schema_names = parquet_file.schema.names
        if original_col not in schema_names:
            available = ', '.join(schema_names)
            raise ValueError(f"Column '{original_col}' does not exist. Available columns: {available}")
        if translated_col not in schema_names:
            available = ', '.join(schema_names)
            raise ValueError(f"Column '{translated_col}' does not exist. Available columns: {available}")
        
        for batch in parquet_file.iter_batches(batch_size=chunk_size, columns=[original_col, translated_col]):
            df = batch.to_pandas()
            for _, row in df.iterrows():
                if max_samples and count >= max_samples:
                    return
                yield {
                    'original': row[original_col],
                    'translated': row[translated_col]
                }
                count += 1
    
    elif suffix in ['.jsonl', '.json']:
        # Stream-read jsonl file
        with open(input_path, 'r') as f:
            for i, line in enumerate(f):
                if max_samples and i >= max_samples:
                    return
                item = json.loads(line)
                # Check fields exist (only check the first record)
                if i == 0:
                    if original_col not in item:
                        available = ', '.join(item.keys())
                        raise ValueError(f"Field '{original_col}' does not exist. Available fields: {available}")
                    if translated_col not in item:
                        available = ', '.join(item.keys())
                        raise ValueError(f"Field '{translated_col}' does not exist. Available fields: {available}")
                
                yield {
                    'original': item[original_col],
                    'translated': item[translated_col]
                }
    
    else:
        raise ValueError(f"Unsupported file format: {suffix}, please use .jsonl or .parquet")


def count_total_records(input_path: str) -> int:
    """Quickly count total records in a file (without reading content)"""
    import subprocess
    input_path = Path(input_path)
    suffix = input_path.suffix.lower()
    
    if suffix == '.parquet':
        # Read parquet metadata directly, instant result
        import pyarrow.parquet as pq
        return pq.ParquetFile(input_path).metadata.num_rows
    elif suffix in ['.jsonl', '.json']:
        # Use wc -l, 10x faster than Python
        try:
            result = subprocess.run(['wc', '-l', str(input_path)], 
                                    capture_output=True, text=True, timeout=600)
            if result.returncode == 0:
                return int(result.stdout.strip().split()[0])
        except:
            pass
        # fallback: return 0, progress bar only shows processed count
        return 0
    return 0


def load_data(input_path: str, max_samples: int = None,
              original_col: str = 'original',
              translated_col: str = 'translated') -> List[Dict]:
    """Load data into memory (for parallel processing)"""
    data = list(iter_data(input_path, max_samples, original_col, translated_col))
    return data


# ============== Parallel Processing ==============

# Global variables for multiprocessing worker to hold tokenizers
_worker_tokenizers = None
_worker_config = None


def _init_worker(config: Dict):
    """Multiprocessing worker init function, loads tokenizers in each subprocess"""
    global _worker_tokenizers, _worker_config
    _worker_config = config
    
    # Suppress warnings in subprocesses
    import os
    os.environ["TRANSFORMERS_VERBOSITY"] = "error"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    
    import warnings
    warnings.filterwarnings("ignore")
    
    # Load tokenizers in subprocess
    _worker_tokenizers = load_all_tokenizers(
        add_special_tokens=config['add_special'],
        special_tokens_path=config['special_tokens_path'],
        selected_tokenizers=config['selected_tokenizers'],
        simulate_tiktoken=config['simulate_tiktoken'],
        cache_dir=config['cache_dir'],
        force_reload=False  # Subprocesses don't need to re-download, use cache
    )


def _process_batch(batch: List[Dict]) -> List[Dict]:
    """Process a batch of data (executed in subprocess)"""
    global _worker_tokenizers
    
    results = []
    for item in batch:
        original = item['original']
        translated = item['translated']
        
        item_result = {}
        for name, tokenizer in _worker_tokenizers.items():
            orig_count = count_tokens(original, tokenizer)
            trans_count = count_tokens(translated, tokenizer)
            item_result[name] = (orig_count, trans_count)
        results.append(item_result)
    
    return results


def _batch_generator(input_path: str, batch_size: int, max_samples: int,
                     original_col: str, translated_col: str):
    """Stream-generate data batches without loading all into memory"""
    batch = []
    count = 0
    
    for item in iter_data(input_path, max_samples, original_col, translated_col):
        batch.append(item)
        count += 1
        if len(batch) >= batch_size:
            yield batch
            batch = []
    
    # Last batch
    if batch:
        yield batch


def analyze_file_parallel(input_path: str, 
                         special_tokens_path: str,
                         add_special: bool,
                         selected_tokenizers: List[str],
                         max_samples: int = None,
                         num_workers: int = None,
                         batch_size: int = 15000,
                         simulate_tiktoken: bool = False,
                         cache_dir: str = None,
                         force_reload: bool = False,
                         original_col: str = 'original',
                         translated_col: str = 'translated') -> Dict[str, TokenStats]:
    """Analyze file in parallel (streaming read + multiprocessing, memory-friendly)"""
    from multiprocessing import Pool, get_context
    
    # Pre-load tokenizers in the main process (to ensure cache exists)
    print("\nPre-loading tokenizers to cache...")
    tokenizers = load_all_tokenizers(
        add_special_tokens=add_special,
        special_tokens_path=special_tokens_path,
        selected_tokenizers=selected_tokenizers,
        simulate_tiktoken=simulate_tiktoken,
        cache_dir=cache_dir,
        force_reload=force_reload
    )
    tokenizer_names = list(tokenizers.keys())
    del tokenizers  # Free tokenizers in main process, subprocesses will load their own
    
    # Quickly count total records (for progress bar)
    print("\nCounting total records...")
    if max_samples:
        total = max_samples
    else:
        total = count_total_records(input_path)
    print(f"Total: {total:,} records")
    
    # Determine number of workers (dynamically adjusted based on data size)
    num_batches = (total + batch_size - 1) // batch_size  # Round up
    if num_workers is None:
        # num_workers = min(CPU cores, num_batches) to avoid spawning excess processes
        num_workers = min(cpu_count(), max(1, num_batches))
    print(f"\nUsing {num_workers} processes (CPU cores: {cpu_count()}, estimated {num_batches} batches)")
    print(f"Batch size: {batch_size:,} records/batch")
    
    # Worker config
    worker_config = {
        'add_special': add_special,
        'special_tokens_path': special_tokens_path,
        'selected_tokenizers': selected_tokenizers,
        'simulate_tiktoken': simulate_tiktoken,
        'cache_dir': cache_dir,
    }
    
    # Initialize stats
    stats = {name: TokenStats(name=name) for name in tokenizer_names}
    
    # Use multiprocessing pool + streaming read
    print(f"Starting streaming multiprocessing (read and process on the fly, memory-friendly)...")
    
    # Use spawn method for process creation
    ctx = get_context('spawn')
    with ctx.Pool(processes=num_workers, initializer=_init_worker, initargs=(worker_config,)) as pool:
        # Stream-generate batches, read and process simultaneously
        batch_gen = _batch_generator(input_path, batch_size, max_samples, original_col, translated_col)
        
        # imap_unordered is faster than imap (order not guaranteed, but we don't need order)
        results_iter = pool.imap_unordered(_process_batch, batch_gen, chunksize=1)
        
        with tqdm(total=total, desc="Processing", unit="records") as pbar:
            for batch_results in results_iter:
                batch_len = len(batch_results)
                for item_result in batch_results:
                    for name, (orig, trans) in item_result.items():
                        stats[name].original_tokens.append(orig)
                        stats[name].translated_tokens.append(trans)
                pbar.update(batch_len)
    
    return stats


def analyze_file_serial(input_path: str,
                       tokenizers: Dict[str, Any],
                       max_samples: int = None,
                       original_col: str = 'original',
                       translated_col: str = 'translated') -> Dict[str, TokenStats]:
    """Analyze file serially (single process, for debugging or small data)"""
    stats = {name: TokenStats(name=name) for name in tokenizers}
    
    # Load data
    data = load_data(input_path, max_samples, original_col, translated_col)
    
    print(f"\nSerially analyzing {len(data)} records...")
    
    for item in tqdm(data):
        original = item['original']
        translated = item['translated']
        
        for name, tokenizer in tokenizers.items():
            orig_count = count_tokens(original, tokenizer)
            trans_count = count_tokens(translated, tokenizer)
            stats[name].original_tokens.append(orig_count)
            stats[name].translated_tokens.append(trans_count)
    
    return stats


def get_analysis_hash(input_path: str, special_tokens_path: str, 
                      original_col: str, translated_col: str,
                      max_samples: int = None) -> str:
    """Compute hash of the analysis config for output file naming"""
    config = {
        "input": str(Path(input_path).resolve()),
        "special_tokens": str(Path(special_tokens_path).resolve()) if special_tokens_path else None,
        "original_col": original_col,
        "translated_col": translated_col,
        "max_samples": max_samples,
    }
    content = json.dumps(config, sort_keys=True)
    return hashlib.md5(content.encode()).hexdigest()[:8]


def print_report(stats: Dict[str, TokenStats], 
                 output_dir: str = None,
                 input_path: str = None,
                 special_tokens_path: str = None,
                 original_col: str = 'original',
                 translated_col: str = 'translated',
                 max_samples: int = None):
    """Print analysis report and save results"""
    print("\n" + "="*100)
    print("Token Count Analysis Report")
    print("="*100)
    
    results = []
    for name, s in sorted(stats.items(), key=lambda x: x[1].reduction_ratio, reverse=True):
        results.append({
            "Tokenizer": name,
            "Original Total Tokens": f"{s.total_original:,}",
            "Translated Total Tokens": f"{s.total_translated:,}",
            "Reduction": f"{s.total_original - s.total_translated:,}",
            "Reduction Ratio": f"{s.reduction_ratio*100:.2f}%",
            "Avg Original": f"{s.avg_original:.1f}",
            "Avg Translated": f"{s.avg_translated:.1f}",
        })
    
    df = pd.DataFrame(results)
    print(df.to_string(index=False))
    
    # Set output directory
    output_dir = output_dir or DEFAULT_OUTPUT_DIR
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Generate output filename: input filename + config hash
    input_name = Path(input_path).stem if input_path else "unknown"
    config_hash = get_analysis_hash(
        input_path or "", special_tokens_path or "",
        original_col, translated_col, max_samples
    )
    output_file = output_path / f"{input_name}_{config_hash}.json"
    
    print(f"\nSaving detailed results to: {output_file}")
    
    # Build detailed results
    detailed = {
        "_meta": {
            "input_file": str(Path(input_path).resolve()) if input_path else None,
            "special_tokens_file": str(Path(special_tokens_path).resolve()) if special_tokens_path else None,
            "original_col": original_col,
            "translated_col": translated_col,
            "max_samples": max_samples,
            "config_hash": config_hash,
        },
        "results": {}
    }
    
    for name, s in stats.items():
        detailed["results"][name] = {
            "total_original": s.total_original,
            "total_translated": s.total_translated,
            "reduction_ratio": s.reduction_ratio,
            "avg_original": s.avg_original,
            "avg_translated": s.avg_translated,
            "sample_count": len(s.original_tokens),
        }
    
    with open(output_file, "w") as f:
        json.dump(detailed, f, indent=2, ensure_ascii=False)
    
    print(f"Output directory: {output_dir}")
    
    return df


def list_available_tokenizers():
    """List all available tokenizers"""
    print("\nHuggingFace Tokenizers:")
    print("-" * 50)
    for name, model_id in HF_TOKENIZERS.items():
        print(f"  {name:25} -> {model_id}")
    
    print("\nOpenAI Tiktoken Tokenizers:")
    print("-" * 50)
    for name, encoding in TIKTOKEN_ENCODINGS.items():
        print(f"  {name:25} -> {encoding}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Analyze token count changes before and after translation (with parallel support)')
    parser.add_argument('input_file', nargs='?', default='stack_translated.parquet',
                       help='Input file, supports .jsonl and .parquet formats (default: stack_translated.parquet)')
    parser.add_argument('-n', '--max-samples', type=int, default=None,
                       help='Maximum number of samples (for quick testing)')
    parser.add_argument('--tokenizers', nargs='+', default=None,
                       help='Specify tokenizer names to use (use --list to see available)')
    parser.add_argument('--no-mirror', action='store_true',
                       help='Do not use mirror (default uses hf-mirror.com)')
    parser.add_argument('--no-special-tokens', action='store_true',
                       help='Do not add special tokens to tokenizers')
    parser.add_argument('--special-tokens-file', default='/data1/zz/new_terminals_py.json',
                       help='Path to special tokens file')
    parser.add_argument('--workers', type=int, default=None,
                       help='Number of parallel workers (default: auto)')
    parser.add_argument('--batch-size', type=int, default=15000,
                       help='Samples per batch, increase for powerful machines e.g. 50000 (default: 15000)')
    parser.add_argument('--serial', action='store_true',
                       help='Use serial mode (for debugging)')
    parser.add_argument('--list', action='store_true',
                       help='List all available tokenizers')
    parser.add_argument('--no-simulate-tiktoken', action='store_true',
                       help='Disable tiktoken simulation mode (default: enabled, each special token counts as 1 token)')
    parser.add_argument('--cache-dir', default=DEFAULT_CACHE_DIR,
                       help=f'Tokenizer cache directory (default: {DEFAULT_CACHE_DIR})')
    parser.add_argument('--force-reload', action='store_true',
                       help='Force re-download tokenizers, ignoring cache')
    parser.add_argument('--clear-cache', action='store_true',
                       help='Clear cache directory and exit')
    parser.add_argument('--original-col', default='original',
                       help='Column/field name for original code (default: original)')
    parser.add_argument('--translated-col', default='translated',
                       help='Column/field name for translated code (default: translated)')
    parser.add_argument('--output-dir', default=DEFAULT_OUTPUT_DIR,
                       help=f'Output directory for results (default: {DEFAULT_OUTPUT_DIR})')
    
    args = parser.parse_args()
    
    # Clear cache
    if args.clear_cache:
        import shutil
        cache_path = Path(args.cache_dir)
        if cache_path.exists():
            shutil.rmtree(cache_path)
            print(f"Cleared cache directory: {cache_path}")
        else:
            print(f"Cache directory does not exist: {cache_path}")
        return
    
    # List available tokenizers
    if args.list:
        list_available_tokenizers()
        return
    
    # Mirror settings
    if args.no_mirror:
        os.environ.pop("HF_ENDPOINT", None)
        print("Using official Hugging Face source")
    else:
        print(f"Using mirror: {os.environ.get('HF_ENDPOINT')}")
    
    add_special = not args.no_special_tokens
    
    simulate_tiktoken = not args.no_simulate_tiktoken
    
    if args.serial:
        # Serial mode
        tokenizers = load_all_tokenizers(
            add_special_tokens=add_special,
            special_tokens_path=args.special_tokens_file,
            selected_tokenizers=args.tokenizers,
            simulate_tiktoken=simulate_tiktoken,
            cache_dir=args.cache_dir,
            force_reload=args.force_reload
        )
        stats = analyze_file_serial(
            args.input_file, tokenizers, args.max_samples,
            original_col=args.original_col,
            translated_col=args.translated_col
        )
    else:
        # Parallel mode
        stats = analyze_file_parallel(
            args.input_file,
            special_tokens_path=args.special_tokens_file,
            add_special=add_special,
            selected_tokenizers=args.tokenizers,
            max_samples=args.max_samples,
            num_workers=args.workers,
            batch_size=args.batch_size,
            simulate_tiktoken=simulate_tiktoken,
            cache_dir=args.cache_dir,
            force_reload=args.force_reload,
            original_col=args.original_col,
            translated_col=args.translated_col
        )
    
    # Print report
    print_report(
        stats,
        output_dir=args.output_dir,
        input_path=args.input_file,
        special_tokens_path=args.special_tokens_file if add_special else None,
        original_col=args.original_col,
        translated_col=args.translated_col,
        max_samples=args.max_samples
    )


if __name__ == "__main__":
    main()
