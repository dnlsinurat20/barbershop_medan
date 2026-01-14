"""
================================================================================
PROJECT: TRIPL3 Barbershop Revenue & Retention Audit
AUTHOR: [Your Name]
DESCRIPTION: 
    End-to-end Data Engineering pipeline.
    1. Ingests raw messy Excel/CSV transaction data.
    2. Performs Advanced Identity Resolution (Fuzzy Logic + Ambiguity Locks).
    3. Generates clean tables for Data Warehousing (Star Schema).
    4. Produces RFM Analysis & Visualizations aligned with SQL NTILE logic.
================================================================================
"""

import pandas as pd
import numpy as np
import glob
import re
import os
import difflib
from collections import defaultdict
import matplotlib.pyplot as plt
import seaborn as sns

# ==============================================================================
# CONFIGURATION
# ==============================================================================
# Input Files (Adjust based on your actual raw data filenames)
RAW_MASTER_FILE = "Pelanggan.csv" 
RAW_TRX_PATTERN = "Transaksi *.csv"

# Output Files
OUTPUT_DIM = "dim_customers_final.csv"
OUTPUT_FACT = "fact_transactions_final.csv"

# Visualization Styling
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 150 # High Definition for LinkedIn Presentation

# ==============================================================================
# MODULE 1: CLEANING UTILITIES
# ==============================================================================

def clean_customer_name(name):
    """
    Standardizes customer names by removing operational noise/metadata.
    Examples: "Faturr Aulia Cust.Dicky" -> "Faturr Aulia"
    """
    if pd.isna(name): return "Unknown"
    name = str(name).strip()
    
    # Regex patterns for noise removal (Priority Order)
    patterns = [
        (r'\(.*\)', ''),                # Remove text inside parentheses
        (r'(?i)\s+cust[.\s].*$', ''),   # Remove 'Cust' suffix and following text
        (r'(?i)\s+cust$', ''),          # Remove trailing 'Cust'
        (r'(?i)\s+sekeluarga.*$', ''),  # Remove family grouping text
        (r'(?i)\s+rombongan.*$', ''),   # Remove group tags
        (r'(?i)\s+triple\s*d.*$', ''),  # Remove branch codes
    ]
    
    for pat, repl in patterns:
        name = re.sub(pat, repl, name)
        
    # Remove extra spaces and apply Title Case
    return re.sub(r'\s+', ' ', name).strip().title()

def parse_receipt_items(details_text):
    """
    Parses unstructured newline-separated items in the receipt.
    Format expected: "Service Name : Quantity"
    """
    valid_items = []
    lines = re.split(r'[\r\n]+', str(details_text).strip())
    
    for line in lines:
        if ':' in line:
            try:
                parts = line.rsplit(':', 1)
                service = parts[0].strip().upper().replace('"', '')
                qty = int(re.sub(r'\D', '', parts[1]))
                valid_items.append((service, qty))
            except:
                continue
    return valid_items

# ==============================================================================
# MODULE 2: ETL PIPELINE (SMART MATCHING LOGIC)
# ==============================================================================

def run_etl_pipeline():
    print("🚀 STARTING ETL PIPELINE...")

    # --- 1. INGESTION (DATA LOADING) ---
    print("[1/5] Ingesting Raw Data...")
    try:
        # engine='python' allows auto-detection of separators (; or ,)
        df_master = pd.read_csv(RAW_MASTER_FILE, sep=None, engine='python')
        print(f"   -> Master Data Loaded: {len(df_master)} rows")
    except Exception as e:
        print(f"   ❌ CRITICAL ERROR: Could not load Master Data. {e}")
        return None

    trx_files = glob.glob(RAW_TRX_PATTERN)
    if not trx_files:
        print("   ❌ CRITICAL ERROR: No transaction files found!")
        return None
        
    df_trx_list = [pd.read_csv(f, sep=None, engine='python') for f in trx_files]
    df_transaksi = pd.concat(df_trx_list, ignore_index=True)
    print(f"   -> Transactions Loaded: {len(df_transaksi)} rows")

    # --- 2. DIMENSION BUILDING (WITH AMBIGUITY MAP) ---
    print("[2/5] Building Identity Map (Ambiguity Lock)...")
    
    # Dynamic column discovery
    col_name = [c for c in df_master.columns if 'nama' in c.lower() or 'pelanggan' in c.lower()][0]
    col_phone = [c for c in df_master.columns if 'telepon' in c.lower() or 'hp' in c.lower()][0]
    
    df_dim = df_master[[col_name, col_phone]].copy()
    df_dim.columns = ['raw_source_name', 'phone_number']
    
    # Generate Clean IDs
    df_dim['original_name'] = df_dim['raw_source_name'].str.strip().str.title()
    df_dim = df_dim.drop_duplicates(subset=['original_name', 'phone_number']).copy()
    df_dim.reset_index(drop=True, inplace=True)
    df_dim['customer_id'] = df_dim.index + 1
    df_dim['clean_name'] = df_dim['original_name'].apply(clean_customer_name)

    # 1. Exact Match Map
    strict_map = df_dim.set_index('original_name')['customer_id'].to_dict()
    
    # 2. Ambiguity Map (Detects duplicate names like 'Rafi')
    ambiguity_map = defaultdict(list)
    for _, row in df_dim.iterrows():
        ambiguity_map[row['clean_name']].append(row['customer_id'])
        
    # 3. Relaxed Map (Only safe for UNIQUE names)
    relaxed_map = {name: ids[0] for name, ids in ambiguity_map.items() if len(ids) == 1}
    valid_unique_names = list(relaxed_map.keys())

    # --- 3. TRANSACTION PROCESSING (IDENTITY RESOLUTION) ---
    print("[3/5] Resolving Identities (Fuzzy Logic + Safety Lock)...")
    
    parsed_data = []
    stats = defaultdict(int)

    for idx, row in df_transaksi.iterrows():
        if pd.isna(row['Rincian']): continue
        
        raw_name = str(row['Pelanggan']).strip().title()
        employee = str(row['Pegawai']).strip().title() if 'Pegawai' in row else "Unknown"
        
        c_id = 0
        match_type = "Unknown"
        
        # LOGIC LEVEL 1: Exact Match (Highest Priority)
        if raw_name in strict_map:
            c_id = strict_map[raw_name]
            match_type = "Exact"
        else:
            # LOGIC LEVEL 2: Fuzzy & Ambiguity Check
            clean_n = clean_customer_name(raw_name)
            candidates = []
            
            # Direct cleaned match?
            if clean_n in ambiguity_map:
                candidates.append(clean_n)
            
            # If not, try Fuzzy Matching
            if not candidates:
                for master_name in valid_unique_names:
                    # First Word Logic (e.g., "Fatur" -> "Faturr")
                    master_first = master_name.split()[0]
                    score_first = difflib.SequenceMatcher(None, clean_n, master_first).ratio()
                    # Full Name Logic
                    score_full = difflib.SequenceMatcher(None, clean_n, master_name).ratio()
                    
                    if score_first >= 0.80 or score_full >= 0.80:
                        candidates.append(master_name)
            
            # DECISION GATE (Ambiguity Safety Lock)
            if len(candidates) == 1:
                best_cand = candidates[0]
                # Ensure the candidate itself isn't ambiguous in the map
                if len(ambiguity_map[best_cand]) == 1:
                    c_id = relaxed_map[best_cand]
                    match_type = "Fuzzy/Smart"
                else:
                    match_type = "Unknown (Ambiguous)"
            elif len(candidates) > 1:
                match_type = "Unknown (Ambiguous)"
            else:
                match_type = "Unknown"

        stats[match_type] += 1

        # Flatten Items
        items = parse_receipt_items(row['Rincian'])
        for service, qty in items:
            parsed_data.append({
                'transaction_id': row['ID'],
                'transaction_date': row['Tanggal'],
                'customer_id': c_id,
                'customer_name_log': raw_name,
                'service_item': service,
                'quantity': qty,
                'total_amount': row['Total'],
                'employee_name': employee,
                'match_type': match_type
            })

    df_fact = pd.DataFrame(parsed_data)
    
    # Audit Report
    print(f"   -> Processing Complete. Total Items: {len(df_fact)}")
    print("   -> Match Statistics:")
    for k, v in stats.items():
        print(f"      - {k}: {v}")

    # --- 4. EXPORT ---
    print("[4/5] Exporting Data for SQL...")
    df_dim.to_csv(OUTPUT_DIM, index=False)
    df_fact.to_csv(OUTPUT_FACT, index=False)
    print(f"   -> Saved: {OUTPUT_DIM}")
    print(f"   -> Saved: {OUTPUT_FACT}")
    
    return df_fact

# ==============================================================================
# MODULE 3: VISUALIZATION & ANALYTICS (SQL-ALIGNED)
# ==============================================================================

def generate_visualizations(df_fact):
    print("[5/5] Generating Business Insights...")
    
    # 1. Deduplicate for RFM (One row per receipt to match SQL DISTINCT ON)
    df_unique = df_fact.drop_duplicates(subset=['transaction_id']).copy()
    
    # Convert date and set snapshot to end of year
    df_unique['transaction_date'] = pd.to_datetime(df_unique['transaction_date'])
    snapshot_date = pd.Timestamp('2025-12-31')
    
    # 2. Aggregation (R-F-M)
    rfm = df_unique.groupby('customer_id').agg({
        'transaction_date': lambda x: (snapshot_date - x.max()).days,
        'transaction_id': 'count',
        'total_amount': 'sum'
    }).rename(columns={
        'transaction_date': 'Recency',
        'transaction_id': 'Frequency',
        'total_amount': 'Monetary'
    })
    
    # Filter Unknowns (ID 0)
    rfm = rfm[rfm.index != 0]

    # 3. SCORING (CRITICAL: Mimics SQL NTILE logic)
    # Use rank(method='first') to handle ties, ensuring even distribution (1-5)
    # preventing qcut errors and matching SQL behavior.
    
    # Recency: Lower is Better (5 is best) -> Labels [5, 4, 3, 2, 1]
    rfm['R_Score'] = pd.qcut(rfm['Recency'].rank(method='first'), 5, labels=[5, 4, 3, 2, 1])
    
    # Frequency: Higher is Better -> Labels [1, 2, 3, 4, 5]
    rfm['F_Score'] = pd.qcut(rfm['Frequency'].rank(method='first'), 5, labels=[1, 2, 3, 4, 5])
    
    # Monetary: Higher is Better -> Labels [1, 2, 3, 4, 5]
    rfm['M_Score'] = pd.qcut(rfm['Monetary'].rank(method='first'), 5, labels=[1, 2, 3, 4, 5])
    
    # Convert scores to integer
    for col in ['R_Score', 'F_Score', 'M_Score']:
        rfm[col] = rfm[col].astype(int)

    # 4. SEGMENTATION LOGIC (Matching Presentation Slide 5)
    def get_segment(row):
        r, f, m = row['R_Score'], row['F_Score'], row['M_Score']
        if r >= 4 and f >= 4 and m >= 4: return 'Champions'
        if f >= 4: return 'Loyal'
        if m >= 4 and f < 3: return 'Big Spenders'
        if r >= 4 and f <= 2: return 'New Customers'
        if r <= 2 and (f >= 3 or m >= 3): return 'At Risk'
        if r <= 2 and f <= 2: return 'Lost'
        return 'Potential'

    rfm['Segment'] = rfm.apply(get_segment, axis=1)
    
    # --- VISUALIZATION 1: REVENUE TREND (For Slide 2 Context) ---
    # Aggregate monthly revenue
    monthly_rev = df_unique.set_index('transaction_date').resample('M')['total_amount'].sum().reset_index()
    
    plt.figure(figsize=(12, 6))
    sns.lineplot(data=monthly_rev, x='transaction_date', y='total_amount', marker='o', linewidth=2.5, color='#06b6d4')
    plt.title('Monthly Revenue Trend (2025)', fontsize=14, fontweight='bold')
    plt.ylabel('Revenue (IDR)')
    plt.xlabel('Date')
    plt.tight_layout()
    plt.savefig('viz_revenue_trend.png')
    print("   -> Viz Saved: viz_revenue_trend.png")

    # --- VISUALIZATION 2: RFM SCATTER PLOT (For Slide 5) ---
    palette = {
        'Champions': '#10b981',      # Emerald Green
        'Loyal': '#3b82f6',          # Blue
        'Big Spenders': '#8b5cf6',   # Purple
        'New Customers': '#eab308',  # Yellow
        'At Risk': '#ef4444',        # Red
        'Lost': '#6b7280',           # Gray
        'Potential': '#f97316'       # Orange
    }

    plt.figure(figsize=(10, 6))
    sns.scatterplot(
        data=rfm, x='Recency', y='Frequency', hue='Segment', 
        size='Monetary', sizes=(20, 300), alpha=0.7, palette=palette
    )
    plt.title('Customer Segmentation Matrix (Recency vs Frequency)', fontsize=14, fontweight='bold')
    plt.xlabel('Recency (Days Ago) - Left is Better')
    plt.ylabel('Frequency (Total Visits) - Top is Better')
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.gca().invert_xaxis() # Invert so recent is on left (optional preference)
    plt.tight_layout()
    plt.savefig('viz_rfm_scatter.png')
    print("   -> Viz Saved: viz_rfm_scatter.png")

    # --- VISUALIZATION 3: SEGMENT DISTRIBUTION (For Slide 5) ---
    plt.figure(figsize=(8, 5))
    order = rfm['Segment'].value_counts().index
    sns.countplot(y='Segment', data=rfm, order=order, palette=palette)
    plt.title('Distribution of Customer Segments', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig('viz_segment_dist.png')
    print("   -> Viz Saved: viz_segment_dist.png")

if __name__ == "__main__":
    processed_data = run_etl_pipeline()
    if processed_data is not None:
        generate_visualizations(processed_data)
        print("\n✅ PROJECT COMPLETED SUCCESSFULLY.")
