import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from tkinter import simpledialog, messagebox
import tkinter as tk
from PIL import Image, ImageTk
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import requests, heapq, json, folium, webbrowser, time

GRAPHOPPER_API_KEY = "97a11d56-20b7-4935-ba99-c945316ef931"

def create_graph():
    return nx.Graph()

def add_location(G, loc):
    G.add_node(loc)

def get_coordinates(location):
    try:
        url = f"https://graphhopper.com/api/1/geocode?q={location}&limit=1&key={GRAPHOPPER_API_KEY}"
        res = requests.get(url).json()
        if res.get("hits"):
            return f"{res['hits'][0]['point']['lat']},{res['hits'][0]['point']['lng']}"
    except:
        pass
    return None

def get_graphhopper_route(o, d):
    oc, dc = get_coordinates(o), get_coordinates(d)
    if not oc or not dc:
        return None, None, None
    url = f"https://graphhopper.com/api/1/route?point={oc}&point={dc}&vehicle=car&key={GRAPHOPPER_API_KEY}&type=json"
    try:
        res = requests.get(url).json()
        if "paths" in res:
            dist = res["paths"][0]["distance"] / 1000
            time_m = res["paths"][0]["time"] / 60000
            return dist, time_m, dist * 0.5
    except:
        pass
    return None, None, None

def add_connection(G, l1, l2):
    d, t, c = get_graphhopper_route(l1, l2)
    if d:
        G.add_edge(l1, l2, distance=d, time=t, cost=c)
        return True
    return False

def dijkstra_algorithm(G, src, tgt, weight="distance"):
    if src not in G or tgt not in G:
        return [], None
    q, visited = [(0, src, [])], set()
    while q:
        cost, node, path = heapq.heappop(q)
        if node in visited:
            continue
        path += [node]
        visited.add(node)
        if node == tgt: 
            return path, cost
        for n in G.neighbors(node):
            if n not in visited:
                w = G[node][n].get(weight, float('inf'))
                heapq.heappush(q, (cost + w, n, path))
    return [], None

def bellman_ford_algorithm(G, src, tgt, weight="distance"):
    try:
        length, path = nx.single_source_bellman_ford(G, src, weight=weight)
        return path[tgt], length[tgt]
    except:
        return [], None

def a_star_algorithm(G, src, tgt, weight="distance"):
    try:
        path = nx.astar_path(G, src, tgt, weight=weight)
        cost = sum(G[path[i]][path[i+1]].get(weight, float('inf')) for i in range(len(path)-1))
        return path, cost
    except:
        return [], None

def compare_algorithms(G, src, tgt, weight, algo1, algo2):
    algo_funcs = {
        "Dijkstra": dijkstra_algorithm,
        "Bellman-Ford": bellman_ford_algorithm,
        "A*": a_star_algorithm
    }
    result = {}
    for name, func in [(algo1, algo_funcs[algo1]), (algo2, algo_funcs[algo2])]:
        start = time.perf_counter()
        path, cost = func(G, src, tgt, weight)
        end = time.perf_counter()
        result[name] = {
            "path": path,
            "cost": cost,
            "time": round((end - start) * 1000, 4)
        }
    return result

def save_graph(G, f="graph_data.json"):
    with open(f, "w") as file:
        json.dump({"nodes": list(G.nodes), "edges": [(u, v, G[u][v]) for u, v in G.edges]}, file)

def load_graph(f="graph_data.json"):
    G = nx.Graph()
    try:
        with open(f) as file:
            data = json.load(file)
            G.add_nodes_from(data["nodes"])
            for u, v, attr in data["edges"]:
                G.add_edge(u, v, **attr)
    except:
        pass
    return G

def show_map(origin, dest):
    oc, dc = get_coordinates(origin), get_coordinates(dest)
    if not oc or not dc:
        messagebox.showerror("Error", "Could not get coordinates.")
        return
    try:
        url = f"https://graphhopper.com/api/1/route?point={oc}&point={dc}&vehicle=car&key={GRAPHOPPER_API_KEY}&type=json&points_encoded=false"
        res = requests.get(url).json()
        if "paths" not in res:
            messagebox.showerror("Error", "No route found.")
            return
        coords = res["paths"][0]["points"]["coordinates"]
        dist = res["paths"][0]["distance"] / 1000
        time_min = res["paths"][0]["time"] / 60000

        mid_lat = (float(oc.split(',')[0]) + float(dc.split(',')[0])) / 2
        mid_lon = (float(oc.split(',')[1]) + float(dc.split(',')[1])) / 2

        m = folium.Map(location=[mid_lat, mid_lon], zoom_start=13)
        folium.PolyLine([(lat, lon) for lon, lat in coords], color="blue", weight=5).add_to(m)

        folium.Marker([float(oc.split(',')[0]), float(oc.split(',')[1])], popup=origin, icon=folium.Icon(color="green")).add_to(m)
        folium.Marker([float(dc.split(',')[0]), float(dc.split(',')[1])], popup=dest, icon=folium.Icon(color="red")).add_to(m)

        detail_html = f"""
        <div style='position: fixed; bottom: 20px; left: 20px; z-index: 1000; background: white; padding: 10px; 
             border: 2px solid #555; border-radius: 8px; box-shadow: 2px 2px 6px rgba(0,0,0,0.3); font-size: 14px;'>
            <b>Route Summary</b><br>
            <b>From:</b> {origin}<br>
            <b>To:</b> {dest}<br>
            <b>Distance:</b> {dist:.2f} km<br>
            <b>Time:</b> {time_min:.1f} minutes
        </div>
        """
        m.get_root().html.add_child(folium.Element(detail_html))

        m.save("map.html")
        webbrowser.open("map.html")
    except Exception as e:
        messagebox.showerror("Error", f"Map error: {e}")

class TravelPlannerGUI(ttk.Window):
    def __init__(self):
        super().__init__(themename="darkly")
        self.title("Optimized Travel Planner")
        self.geometry("1000x700")
        self.graph = load_graph()
        self.frames = {}

        sidebar = ttk.Frame(self, padding=15)
        sidebar.pack(side="left", fill="y")

        ttk.Label(sidebar, text="Navigation", font=("Helvetica", 16, "bold")).pack(pady=10)

        buttons = [
            ("Home", HomePage),
            ("Team", TeamPage),
            ("Graph", GraphPage),
            ("Dijkstra", AlgorithmPage),
            ("Comparator", ComparatorPage)
        ]

        for text, page in buttons:
            ttk.Button(sidebar, text=text, bootstyle="primary", width=20,
                       command=lambda name=page.__name__: self.show_frame(name)).pack(pady=7)

        container = ttk.Frame(self, padding=10)
        container.pack(side="right", fill="both", expand=True)

        for Page in (HomePage, TeamPage, GraphPage, AlgorithmPage, ComparatorPage):
            frame = Page(container, self)
            self.frames[Page.__name__] = frame
            frame.place(relwidth=1, relheight=1)
            if Page.__name__ == "GraphPage":
                self.graph_page = frame

        self.show_frame("HomePage")

    def show_frame(self, name):
        self.frames[name].tkraise()

class HomePage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        ttk.Label(self, text="Travel Planner Dashboard", font=("Helvetica", 22, "bold")).pack(pady=30)

        ttk.Button(self, text="Add Location", bootstyle="success", command=self.add_location).pack(pady=5)
        ttk.Button(self, text="Add Connection", bootstyle="info", command=self.add_connection).pack(pady=5)
        ttk.Button(self, text="Find Shortest Path", bootstyle="primary", command=self.shortest_path).pack(pady=5)
        ttk.Button(self, text="View Real-Time Map", bootstyle="warning", command=self.view_map_directly).pack(pady=5)
        ttk.Button(self, text="Save & Exit", bootstyle="danger", command=self.save_and_exit).pack(pady=20)

    def add_location(self):
        loc = simpledialog.askstring("Add Location", "Enter location name:")
        if loc:
            add_location(self.controller.graph, loc)
            self.controller.graph_page.draw_graph()

    def add_connection(self):
        l1 = simpledialog.askstring("Location 1", "Enter first location:")
        l2 = simpledialog.askstring("Location 2", "Enter second location:")
        if l1 and l2:
            if add_connection(self.controller.graph, l1, l2):
                messagebox.showinfo("Success", f"Connected {l1} and {l2}")
                self.controller.graph_page.draw_graph()
            else:
                messagebox.showerror("Error", "Connection failed")

    def shortest_path(self):
        src = simpledialog.askstring("Source", "Enter source:")
        tgt = simpledialog.askstring("Destination", "Enter destination:")
        weight = simpledialog.askstring("Weight", "Optimize by (distance/time/cost):")
        path, val = dijkstra_algorithm(self.controller.graph, src, tgt, weight)
        if path:
            messagebox.showinfo("Path", f"{' -> '.join(path)}\nTotal {weight}: {val:.2f}")
            show_map(src, tgt)
        else:
            messagebox.showerror("No Path", "Path not found")

    def view_map_directly(self):
        src = simpledialog.askstring("Source", "Enter source:")
        dst = simpledialog.askstring("Destination", "Enter destination:")
        if src and dst:
            show_map(src, dst)

    def save_and_exit(self):
        save_graph(self.controller.graph)
        self.controller.quit()

class GraphPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        ttk.Label(self, text="Graph View", font=("Helvetica", 20, "bold")).pack(pady=10)

        self.fig, self.ax = plt.subplots(figsize=(8, 6))
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.pack()

        self.draw_graph()

    def draw_graph(self):
        self.ax.clear()
        G = self.controller.graph
        if G.number_of_nodes() == 0:
            self.ax.text(0.5, 0.5, "Graph is empty", fontsize=16, ha='center')
        else:
            pos = nx.spring_layout(G, seed=42)
            nx.draw(G, pos, with_labels=True, node_color='skyblue', edge_color='gray',
                    font_weight='bold', node_size=700, ax=self.ax)

            edge_labels = {
                (u, v): f"D:{d['distance']:.1f}km\nT:{d['time']:.1f}m\nC:{d['cost']:.1f}"
                for u, v, d in G.edges(data=True)
            }
            nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_size=8, ax=self.ax, font_color='darkgreen')

        self.canvas.draw()

class TeamPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        ttk.Label(self, text="Meet the Team", font=("Helvetica", 20, "bold")).pack(pady=20)
        frame = ttk.Frame(self)
        frame.pack()
        for i in range(4):
            try:
                img = Image.open(f"member{i+1}.jpg").resize((120, 120))
                photo = ImageTk.PhotoImage(img)
                lbl = ttk.Label(frame, image=photo)
                lbl.image = photo
                lbl.grid(row=0, column=i, padx=15)
                ttk.Label(frame, text=f"Member {i+1}", font=("Helvetica", 12)).grid(row=1, column=i, pady=5)
            except:
                ttk.Label(frame, text=f"Photo {i+1} missing").grid(row=0, column=i)

class AlgorithmPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        info = (
            "Dijkstra's Algorithm:\n"
            "- Finds shortest path between nodes.\n"
            "- Uses a priority queue.\n"
            "- Works on non-negative weighted graphs."
        )
        ttk.Label(self, text="Dijkstra's Algorithm", font=("Helvetica", 20, "bold")).pack(pady=20)
        ttk.Label(self, text=info, font=("Helvetica", 12), wraplength=600, justify="left").pack(pady=10)

class ComparatorPage(ttk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        ttk.Label(self, text="Algorithm Comparator", font=("Helvetica", 20, "bold")).pack(pady=10)

        self.algo1 = ttk.Combobox(self, values=["Dijkstra", "Bellman-Ford", "A*"])
        self.algo2 = ttk.Combobox(self, values=["Dijkstra", "Bellman-Ford", "A*"])
        self.algo1.set("Dijkstra")
        self.algo2.set("A*")
        self.algo1.pack(pady=5)
        self.algo2.pack(pady=5)

        self.weight = ttk.Combobox(self, values=["distance", "time", "cost"])
        self.weight.set("distance")
        self.weight.pack(pady=5)

        ttk.Button(self, text="Compare Algorithms", bootstyle="primary", command=self.compare).pack(pady=10)
        self.output = tk.Text(self, height=15, width=80)
        self.output.pack(pady=10)

    def compare(self):
        src = simpledialog.askstring("Source", "Enter source:")
        tgt = simpledialog.askstring("Target", "Enter target:")
        if not src or not tgt:
            return
        results = compare_algorithms(self.controller.graph, src, tgt, self.weight.get(), self.algo1.get(), self.algo2.get())
        self.output.delete("1.0", "end")
        for name, data in results.items():
            self.output.insert("end", f"{name} Algorithm:\n")
            self.output.insert("end", f"Path: {' -> '.join(data['path']) if data['path'] else 'No path found'}\n")
            self.output.insert("end", f"Total {self.weight.get()}: {data['cost']}\n")
            self.output.insert("end", f"Execution Time: {data['time']} ms\n\n")

if __name__ == "__main__":
    app = TravelPlannerGUI()
    app.mainloop()
