import tkinter as tk
from tkinter import ttk
from db.connect import get_database_connection
import os
import pandas as pd
import datetime

class DatabaseGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Database Connection Tool")
        
        # Server Selection
        self.server_frame = ttk.LabelFrame(root, text="Server Selection")
        self.server_frame.pack(padx=10, pady=5, fill="x")
        
        self.server_var = tk.StringVar(value="anton")
        self.servers = ["anton", "production", "enigma"]
        for server in self.servers:
            ttk.Radiobutton(self.server_frame, text=server, 
                          variable=self.server_var, value=server).pack(side=tk.LEFT)
        
        # Connect Button
        ttk.Button(root, text="Connect", command=self.connect_database).pack(pady=5)
        
        # Database Selection
        self.db_frame = ttk.LabelFrame(root, text="Database Selection")
        self.db_frame.pack(padx=10, pady=5, fill="x")
        self.db_var = tk.StringVar(value="Qatar_poc")
        self.db_listbox = tk.Listbox(self.db_frame, height=5)
        self.db_listbox.pack(fill="x")
        
        # Site ID Entry
        self.site_frame = ttk.LabelFrame(root, text="Site IDs (comma-separated)")
        self.site_frame.pack(padx=10, pady=5, fill="x")
        self.site_entry = ttk.Entry(self.site_frame)
        self.site_entry.pack(fill="x")
        #folder path
        self.folder_frame = ttk.LabelFrame(root, text="Folder Path")
        self.folder_frame.pack(padx=10, pady=5, fill="x")
        self.folder_entry = ttk.Entry(self.folder_frame)
        self.folder_entry.pack(fill="x")
        # Asset Type Selection
        self.asset_frame = ttk.LabelFrame(root, text="Asset Type")
        self.asset_frame.pack(padx=10, pady=5, fill="x")
        self.asset_var = tk.StringVar(value="fixed")
        for asset_type in ["fixed", "linear", "single_linear"]:
            ttk.Radiobutton(self.asset_frame, text=asset_type, 
                          variable=self.asset_var, value=asset_type).pack(side=tk.LEFT)
        
        # Process Button
        ttk.Button(root, text="Process Assets", command=self.process_assets).pack(pady=10)

    def connect_database(self):
        try:
            self.connection = get_database_connection(self.server_var.get())
            cursor = self.connection.cursor()
            cursor.execute("SHOW DATABASES")
            databases = [db[0] for db in cursor.fetchall()]
            
            self.db_listbox.delete(0, tk.END)
            for db in databases:
                self.db_listbox.insert(tk.END, db)
                if db == "Test_seekright":
                    self.db_listbox.selection_set(databases.index(db))
            
            cursor.close()
        except Exception as e:
            tk.messagebox.showerror("Error", f"Connection failed: {str(e)}")

    def get_dict(self,assets):
        id_dict={}
        id_list_dict={}
        # print(assets)
        for value in assets:
            if value[1] not in id_list_dict:
                id_list_dict[value[1]] = []
            id_list_dict[value[1]].append(value[0])
            id_dict[value[1]] = value[0]  # Keep last ID for backward compatibility
        # Store the full mapping for linear assets
        self.id_list_mapping = id_list_dict
        return id_dict
    
    def process_assets(self):
        selected_db = self.db_listbox.get(self.db_listbox.curselection())
        site_ids = [sid.strip() for sid in self.site_entry.get().split(",")]
        asset_type = self.asset_var.get()
        folder=self.folder_entry.get()
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {selected_db}")
            
            # Query to get assets based on site_ids
            site_ids_str = ",".join([f"'{sid}'" for sid in site_ids])
            if asset_type == "linear":
                query = f"SELECT id,row_id FROM {selected_db}.tbl_site_asset WHERE site_id IN ({site_ids_str}) and image_path like '%,%'"
            else:
                query = f"SELECT id,row_id FROM {selected_db}.tbl_site_asset WHERE site_id IN ({site_ids_str}) and image_path not like '%,%'"
            cursor.execute(query)
            assets = cursor.fetchall()
            id_dict=self.get_dict(assets)
            if asset_type == "linear":
                self.process_linear_assets(id_dict,folder,selected_db,cursor)
            else:
                self.process_fixed_and_single_linear_assets(id_dict,folder,selected_db,cursor)                
            cursor.close()
        except Exception as e:
            tk.messagebox.showerror("Error", f"Processing failed: {str(e)}")
    def comment_generator(self,action):
        now = datetime.datetime.now()
        timestamp = now.strftime("%Y-%m-%d %H:%M:%S")
        comment=f"{action} via KML update tool on {timestamp}"
        return comment
    
    def process_fixed_and_single_linear_assets(self, assets,folder,db,cur):
        # Implementation for fixed assets
        
        update_query_id=f"Update {db}.tbl_site_asset set latitude=%s,longitude=%s ,Description=%s where id=%s" 
        update_query_row_id=f"Update {db}.tbl_site_asset set latitude=%s,longitude=%s ,Description=%s where row_id=%s" 
        delete_query_id=f"Update {db}.tbl_site_asset set deleted=1,Description=%s where id=%s"
        delete_query_row_id=f"Update {db}.tbl_site_asset set deleted=1,Description=%s where row_id=%s"
        # print(assets)

        for root, dirs, files in os.walk(folder):
            for file in files:
                if not file.endswith('.csv'):
                    continue
                file=os.path.join(root, file)
                print(file)
                df=pd.read_csv(file)
                if 'modified' not in df.columns or 'marker_type' in df.columns:
                    continue
                for i in range(len(df['row_id'])):
                    if df['deleted'][i]=="No" and df['modified'][i]=="Yes":
                        id_=assets[df['row_id'][i]]
                        if id_ != df['row_id'][i]:
                            print("Updated latlong with id ",df['row_id'][i],id_)
                            # ids.append(id_)
                            cur.execute(update_query_id,(df['latitude'][i],df['longitude'][i],self.comment_generator("Updated"),id_))

                        else:
                            print("Updated latlong with row_id ",df['row_id'][i])
                            cur.execute(update_query_row_id,(df['latitude'][i],df['longitude'][i],self.comment_generator("updated"),df['row_id'][i]))
                    elif df['deleted'][i]=="Yes":
                        id_=assets[df['row_id'][i]]
                        if id_ != df['row_id'][i]:
                            print("Deleted  with id ",df['row_id'][i],id_)
                            print(self.comment_generator("Deleted"),id_)
                            # ids.append(id_)
                            cur.execute(delete_query_id,(self.comment_generator("Deleted"),id_))

                        else:
                            print("deleted with row_id ",df['row_id'][i])
                            print(self.comment_generator("Deleted"),df['row_id'][i])
                            cur.execute(delete_query_row_id,(self.comment_generator("Deleted"),df['row_id'][i]))
        self.connection.commit()
        exit()
    def replace_row_id_with_id(self,row_id,mapping):
        """Replace row_id with list of ids using the mapping dictionary."""
        return self.id_list_mapping.get(row_id, [row_id])
    def add_n_e(self,lat,lon):
        # return "N"+str(lat)+"E"+str(lon)
        lat=str(lat)
        lon=str(lon)
        if "-" in lat or "-" in lon :
            lat=lat.replace("-","")
            lon=lon.replace("-","")
            return f'S{lat}W{lon}'    
        return f'N{lat}E{lon}'

    def update(self,updation_rows,cur,query,mapping,comment):
        data = []
        for row in updation_rows:
            ids = self.replace_row_id_with_id(row.row_id, mapping)
            for id_ in ids:
                data.append((self.add_n_e(row.coord_lat, row.coord_lng), f"{comment}", id_))
        print("data",data)
        cur.executemany(query,data)

    def delete_rows(self,deleted_rows,cur,delete_query,mapping,deleted_comment):
        print("delete rows ",deleted_rows)
        data = []
        for row in deleted_rows:
            ids = self.replace_row_id_with_id(row.row_id, mapping)
            for id_ in ids:
                data.append((f"{deleted_comment}", id_))
        cur.executemany(delete_query,data)




    def update_middle(self,updation_rows,cur,query,mapping,comment):
        data = []
        for row in updation_rows:
            ids = self.replace_row_id_with_id(row.row_id, mapping)
            for id_ in ids:
                data.append((row.coord_lat, row.coord_lng, f"{comment}", id_))
        cur.executemany(query,data)

    def process_linear_assets(self, assets,folder,db,cur):
        # Implementation for linear assets
        middle_query=f"Update {db}.tbl_site_asset set latitude=%s,longitude=%s ,Description=%s where id=%s"
        start_query=f"Update {db}.tbl_site_asset set start_latitude=%s,start_longitude=%s ,Description=%s where id=%s"
        end_query=f"Update {db}.tbl_site_asset set end_latitude=%s,end_longitude=%s ,Description=%s where id=%s"
        delete_query=f"Update {db}.tbl_site_asset set deleted=1,Description=%s where id=%s"
        current_time=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for root, dirs, files in os.walk(folder):
            for file in files:
                if file.endswith('.csv'):
                    df=pd.read_csv(os.path.join(root, file))
                    if 'marker_type' not in df.columns:
                        continue
                    for i in range(len(df['type'])):
                        start_updation = [row for row in df.itertuples() if row.modified == "Yes" and row.marker_type=="start" ]
                        end_updation = [row for row in df.itertuples() if row.modified == "Yes" and row.marker_type=="end" ]
                        middle_updation = [row for row in df.itertuples() if row.modified == "Yes" and row.marker_type=="middle" ]
                        deleted_rows=[row for row in df.itertuples() if row.deleted=="Yes"]
                    start_query = f"""
                    UPDATE {db}.tbl_site_asset 
                    SET start_latlong = %s, county = CONCAT(COALESCE(county, ''), %s) 
                    WHERE id = %s and asset_type in (3,4);
                    """

                    end_query = f"""
                        UPDATE {db}.tbl_site_asset
                        SET end_latlong = %s, county = CONCAT(COALESCE(county, ''), %s) 
                        WHERE id = %s and asset_type in (3,4);
                    """

                    middle_query = f"""
                        UPDATE {db}.tbl_site_asset 
                        SET latitude = %s, longitude = %s, county = CONCAT(COALESCE(county, ''), %s) 
                        WHERE id = %s;
                    """

                    delete_query=f"Update {db}.tbl_site_asset set deleted=1 ,Description=%s where id=%s"
                    deleted_comment=f"Deleted after kml verification {current_time}"
                    self.delete_rows(deleted_rows,cur,delete_query,assets,deleted_comment)
                    start_comment="s"
                    # start_query="Update Motorway.tbl_site_asset set start_latlong=%s , county =CONCAT(county,%s) where id=%s"
                    self.update(start_updation,cur,start_query,assets,start_comment)

                    end_comment="e"
                    # end_query="Update Motorway.tbl_site_asset set end_latlong=%s , county = CONCAT(county,%s) where id=%s"
                    self.update(end_updation,cur,end_query,assets,end_comment)

                    middle_comment="m"
                    # middle_query ="Update Motorway.tbl_site_asset set latitude=%s,longitude=%s , county = CONCAT(county,%s) where id=%s"
                    self.update_middle(middle_updation,cur,middle_query,assets,middle_comment)
        self.connection.commit()
        exit()

if __name__ == "__main__":
    root = tk.Tk()
    app = DatabaseGUI(root)
    root.mainloop()