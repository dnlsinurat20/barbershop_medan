💈 TRIPL3 Barbershop: Revenue & Retention Audit (End-to-End Data Science Project)

📌 Project Overview

Is the business stagnating? That was the key question from the owner of TRIPL3 Barbershop. Despite high traffic during the festive season (Lebaran/March), monthly revenue appeared flat in subsequent months.

This project is a comprehensive data audit designed to:

Clean & Standardize messy transaction logs (Excel/CSV) using Python.

Resolve Identity Issues (e.g., merging "Fatur" and "Faturr") using Fuzzy Logic.

Build a Data Warehouse (Star Schema) in PostgreSQL to fix reporting bugs.

Analyze Customer Behavior using RFM Segmentation to propose actionable strategies.

🛠️ The Tech Stack

ETL & Cleaning: Python (pandas, glob, re)

Advanced Matching: Python (difflib for Fuzzy Logic)

Data Warehousing: PostgreSQL (Star Schema Design)

Analysis & Viz: SQL Window Functions, matplotlib, seaborn

🔍 Key Challenges Solved

1. The "Dirty Data" Problem

Issue: Customer names were inconsistent (e.g., Rafi, Rafi Cust.David, Rafi (Teman)). Traditional SQL joins failed, treating them as different people.

Solution: Developed a Smart-Matching Algorithm with 3 layers of logic:

✅ Exact Match: Direct lookup.

⚠️ Similarity Check: Using Levenshtein distance (>80% similarity) to catch typos.

🔒 Ambiguity Lock: Automatically flagging names like "Rafi" that belong to multiple unique IDs to prevent false positives.

2. The "Cartesian Product" Bug

Issue: A naive SQL join between Transactions and Items caused visit counts to inflate by 2500% (e.g., one customer showing 625 visits/year).

Solution: Implemented Common Table Expressions (CTE) with DISTINCT ON logic to pre-aggregate unique receipts before joining with customer dimensions.

📊 Business Insights (RFM Analysis)

Myth: "Old customers are churning."
Fact: "Retention is remarkably high (73%). The problem is Acquisition."

Using Recency, Frequency, Monetary (RFM) analysis, we discovered:

73% of the customer base consists of Loyal & Champions segments.

The "Stagnation" is actually a normalization of traffic after the seasonal spike, exacerbated by a lack of new customer inflow.

15% of high-value customers are in the "At Risk" zone and need immediate reactivation.

🚀 Strategic Recommendations

Stop Mass Discounts: "Champions" are price-insensitive. Discounts burn margin without driving incremental visits.

Launch Referral Program: Leverage the high satisfaction rate (73% retention) to turn loyal customers into promoters for new acquisition.

Targeted "We Miss You" Campaign: Send personal WhatsApp blasts only to the "At Risk" segment to prevent permanent churn.

📂 Repository Structure

File

Description

main_analysis.py

The complete ETL pipeline (Cleaning -> Logic -> Viz)

requirements.txt

Python dependencies

sql_queries/

(Optional) Folder for raw SQL scripts used in Beekeeper

visualizations/

Output charts (RFM Scatter Plot, etc.)

Created by Daniel Sinurat
