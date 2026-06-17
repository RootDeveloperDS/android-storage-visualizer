import os
import pandas as pd
import plotly.express as px

def parse_raw_data(file_path):
    print("[*] Parsing raw ADB dump...")
    data = []
    
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) == 2:
                size_kb, path = parts
                try:
                    # Convert Kilobytes to Megabytes for clean metrics and to capture smaller files
                    size_mb = float(size_kb) / 1024.0
                    data.append([size_mb, path])
                except ValueError:
                    continue

    df = pd.DataFrame(data, columns=['Size_MB', 'Path'])
    return df

def process_hierarchy(df):
    print("[*] Building file system hierarchy...")
    # Clean paths for better root labels
    df['Clean_Path'] = (
        df['Path']
        .str.replace('/storage/emulated/0', 'Storage/Internal_Storage', regex=False)
        .str.replace('/sdcard', 'Storage/SD_Card', regex=False)
        .str.replace('/storage', 'Storage', regex=False)
    )
    
    # Remove directory summaries (non-leaf rows) to prevent Plotly crash
    df = df.sort_values('Clean_Path').reset_index(drop=True)
    shifted_paths = df['Clean_Path'].shift(-1, fill_value='')
    paths_with_slash = df['Clean_Path'] + '/'
    is_parent = [s.startswith(p) for s, p in zip(shifted_paths, paths_with_slash)]
    df = df[~pd.Series(is_parent, index=df.index)].copy()
    
    return df

def generate_insights(df):
    print("\n=== SYSTEM STORAGE BREAKDOWN (TOP CONSUMERS) ===")
    # Filter for individual files or immediate subdirectories to find culprits
    top_consumers = df.sort_values(by='Size_MB', ascending=False).head(15)
    for idx, row in top_consumers.iterrows():
        print(f"{row['Size_MB']:>8.1f} MB  --> {row['Path']}")
    print("===============================================\n")

def format_size(size_mb):
    if size_mb >= 1024.0:
        return f"{size_mb / 1024.0:.2f} GB ({size_mb:,.1f} MB)"
    elif size_mb >= 1.0:
        return f"{size_mb:.2f} MB ({size_mb:,.1f} MB)"
    else:
        return f"{size_mb * 1024.0:.1f} KB ({size_mb:,.2f} MB)"

class StorageNode:
    def __init__(self, name, full_path):
        self.name = name
        self.full_path = full_path
        self.size_mb = 0.0
        self.children = {}

def build_tree(df_leaves):
    root = StorageNode("Storage", "Storage")
    
    for idx, row in df_leaves.iterrows():
        path = row['Clean_Path']
        size = row['Size_MB']
        
        parts = path.split('/')
        if not parts or parts[0] != 'Storage':
            continue
            
        current = root
        for i, part in enumerate(parts[1:], start=1):
            sub_path = "/".join(parts[:i+1])
            if part not in current.children:
                current.children[part] = StorageNode(part, sub_path)
            current = current.children[part]
        current.size_mb += size
        
    return root

def calculate_sizes(node):
    if not node.children:
        return node.size_mb
    
    total = 0.0
    for child in node.children.values():
        total += calculate_sizes(child)
    
    node.size_mb = total
    return total

def flatten_tree(node, ids, labels, parents, values, formatted_sizes):
    ids.append(node.full_path)
    labels.append(node.name)
    
    if '/' in node.full_path:
        parent_path = node.full_path.rsplit('/', 1)[0]
    else:
        parent_path = ""
    parents.append(parent_path)
    
    values.append(node.size_mb)
    formatted_sizes.append(format_size(node.size_mb))
    
    if not node.children:
        return
        
    small_files_total = 0.0
    
    for child in node.children.values():
        if child.size_mb >= 1.0:
            flatten_tree(child, ids, labels, parents, values, formatted_sizes)
        else:
            small_files_total += child.size_mb
            
    if small_files_total > 0:
        small_id = node.full_path + "/Small_Files_(<1MB)"
        ids.append(small_id)
        labels.append("Small Files (< 1MB)")
        parents.append(node.full_path)
        values.append(small_files_total)
        formatted_sizes.append(format_size(small_files_total))

def visualize_storage(df):
    print("[*] Building tree and formatting sizes...")
    
    root = build_tree(df)
    calculate_sizes(root)
    
    ids = []
    labels = []
    parents = []
    values = []
    formatted_sizes = []
    
    flatten_tree(root, ids, labels, parents, values, formatted_sizes)
    
    total_mb = root.size_mb
    total_gb = total_mb / 1024.0
    
    print("[*] Rendering interactive Treemap...")
    fig = px.treemap(
        names=labels,
        ids=ids,
        parents=parents,
        values=values,
        branchvalues='total',
        title=f'Android Storage Breakdown<br><sup>Deep Scan | Total Scanned: {total_gb:.2f} GB ({total_mb:,.1f} MB)</sup>',
        color=values,
        color_continuous_scale='Darkmint',
        custom_data=[formatted_sizes]
    )
    
    fig.update_traces(
        textinfo="label+value+percent parent",
        texttemplate="%{label}<br>%{value:,.1f} MB",
        hovertemplate=(
            "<b>Directory / File:</b> %{label}<br>"
            "<b>Size:</b> %{customdata[0]}<br>"
            "<b>Share of Parent Folder:</b> %{percentParent:.2%}<br>"
            "<b>Share of Total Storage:</b> %{percentRoot:.2%}<br>"
            "<extra></extra>"
        )
    )
    
    output_html = "storage_visualisation.html"
    fig.write_html(output_html)
    print(f"[+] Success! Visual graph saved to: {os.path.abspath(output_html)}")
    os.system(f"start {output_html}") # Auto-opens in your default browser

if __name__ == "__main__":
    input_file = "raw_storage.txt"
    if not os.path.exists(input_file):
        print(f"[-] Error: {input_file} not found. Run the ADB command first.")
    else:
        df = parse_raw_data(input_file)
        df = process_hierarchy(df)
        generate_insights(df)
        visualize_storage(df)
