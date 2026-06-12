import tkinter as tk
from tkinter import ttk, messagebox
import requests, folium, webbrowser, networkx as nx, heapq, time
from math import radians, sin, cos, sqrt, atan2

GRAPHOPPER_API_KEY = "97a11d56-20b7-4935-ba99-c945316ef931"

def get_coordinates(place):
    try:
        url = f"https://graphhopper.com/api/1/geocode?q={place}&limit=1&key={GRAPHOPPER_API_KEY}"
        data = requests.get(url).json()

        if data.get("hits"):
            p = data["hits"][0]["point"]
            return (p["lat"], p["lng"])
    except:
        return None

def heuristic(a, b):
    R = 6371

    lat1, lon1 = radians(a[0]), radians(a[1])
    lat2, lon2 = radians(b[0]), radians(b[1])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2

    return 2 * R * atan2(sqrt(h), sqrt(1 - h))

def fetch_route(src, dst):

    s = get_coordinates(src)
    d = get_coordinates(dst)

    if not s or not d:
        return None

    try:
        url = (
            f"https://graphhopper.com/api/1/route?"
            f"point={s[0]},{s[1]}"
            f"&point={d[0]},{d[1]}"
            f"&vehicle=car"
            f"&points_encoded=false"
            f"&key={GRAPHOPPER_API_KEY}"
        )

        data = requests.get(url).json()

        if "paths" not in data:
            return None

        return data["paths"][0]

    except:
        return None

def build_graph(coords):

    G = nx.Graph()

    points = [(lat, lon) for lon, lat in coords]

    for p in points:
        G.add_node(p)

    for i in range(len(points) - 1):

        p1 = points[i]
        p2 = points[i + 1]

        dist = heuristic(p1, p2)

        G.add_edge(p1, p2, weight=dist)

    # Extra random alternate routes
    for i in range(len(points) - 5):

        p1 = points[i]
        p2 = points[i + 5]

        dist = heuristic(p1, p2) * 1.4

        G.add_edge(p1, p2, weight=dist)

    for i in range(len(points) - 8):

        p1 = points[i]
        p2 = points[i + 8]

        dist = heuristic(p1, p2) * 1.6

        G.add_edge(p1, p2, weight=dist)

    return G, points[0], points[-1]

def dijkstra(G, start, goal):

    begin = time.perf_counter()

    pq = [(0, start, [])]

    visited = set()

    explored = 0

    while pq:

        explored += 1

        cost, node, path = heapq.heappop(pq)

        if node in visited:
            continue

        visited.add(node)

        path += [node]

        if node == goal:

            return {
                "path": path,
                "cost": cost,
                "visited": explored,
                "time": (time.perf_counter() - begin) * 1000
            }

        for n in G.neighbors(node):

            if n not in visited:

                w = G[node][n]["weight"]

                heapq.heappush(
                    pq,
                    (cost + w, n, path)
                )

def a_star(G, start, goal):

    begin = time.perf_counter()

    pq = [(0, 0, start, [])]

    visited = set()

    explored = 0

    while pq:

        explored += 1

        f, g, node, path = heapq.heappop(pq)

        if node in visited:
            continue

        visited.add(node)

        path += [node]

        if node == goal:

            return {
                "path": path,
                "cost": g,
                "visited": explored,
                "time": (time.perf_counter() - begin) * 1000
            }

        for n in G.neighbors(node):

            if n not in visited:

                edge = G[node][n]["weight"]

                new_g = g + edge

                h = heuristic(n, goal)

                new_f = new_g + h

                heapq.heappush(
                    pq,
                    (new_f, new_g, n, path)
                )

def create_map(src, dst, route, algo):

    coords = route["points"]["coordinates"]

    distance = route["distance"] / 1000
    hours = route["time"] / 3600000

    start = (coords[0][1], coords[0][0])
    end = (coords[-1][1], coords[-1][0])

    mid = (
        (start[0] + end[0]) / 2,
        (start[1] + end[1]) / 2
    )

    m = folium.Map(location=mid, zoom_start=7)

    route_points = [(lat, lon) for lon, lat in coords]

    folium.PolyLine(
        route_points,
        color="blue",
        weight=6
    ).add_to(m)

    folium.Marker(
        start,
        popup=src,
        icon=folium.Icon(color="green")
    ).add_to(m)

    folium.Marker(
        end,
        popup=dst,
        icon=folium.Icon(color="red")
    ).add_to(m)

    info = f"""
    <div style="
    position:fixed;
    bottom:30px;
    left:30px;
    z-index:9999;
    background:white;
    padding:15px;
    width:250px;
    border-radius:10px;
    box-shadow:2px 2px 10px rgba(0,0,0,0.4);
    font-size:14px;
    ">
    <h4>Route Information</h4>
    <b>Source:</b> {src}<br>
    <b>Destination:</b> {dst}<br>
    <b>Distance:</b> {distance:.2f} km<br>
    <b>Time:</b> {hours:.2f} hrs<br>
    <b>Algorithm:</b> {algo}
    </div>
    """

    link = f"https://www.google.com/search?q=book+tickets+from+{src}+to+{dst}"

    ticket = f"""
    <div style="
    position:fixed;
    bottom:30px;
    right:30px;
    z-index:9999;
    background:white;
    padding:15px;
    width:260px;
    border-radius:10px;
    box-shadow:2px 2px 10px rgba(0,0,0,0.4);
    font-size:14px;
    ">
    <h4>Ticket Booking</h4>
    <a href="{link}" target="_blank">
    Search Tickets for {src} → {dst}
    </a>
    </div>
    """

    m.get_root().html.add_child(folium.Element(info))
    m.get_root().html.add_child(folium.Element(ticket))

    m.save("route_map.html")

    webbrowser.open("route_map.html")

class SmartTravelPlanner:

    def __init__(self, root):

        self.root = root

        root.title("Smart Travel Planner")
        root.geometry("950x600")
        root.configure(bg="#f1f5f9")

        sidebar = tk.Frame(
            root,
            bg="#0f172a",
            width=220
        )

        sidebar.pack(side="left", fill="y")

        tk.Label(
            sidebar,
            text="Travel Planner",
            bg="#0f172a",
            fg="white",
            font=("Arial", 18, "bold")
        ).pack(pady=30)

        main = tk.Frame(
            root,
            bg="#f1f5f9"
        )

        main.pack(fill="both", expand=True)

        tk.Label(
            main,
            text="++Route Optimization System",
            bg="#f1f5f9",
            font=("Arial", 22, "bold")
        ).pack(pady=25)

        form = tk.Frame(
            main,
            bg="white",
            padx=20,
            pady=20
        )

        form.pack(pady=10)

        tk.Label(
            form,
            text="Source",
            bg="white",
            font=("Arial", 12)
        ).grid(row=0, column=0, pady=10)

        self.source = ttk.Entry(
            form,
            width=35
        )

        self.source.grid(row=0, column=1, padx=10)

        tk.Label(
            form,
            text="Destination",
            bg="white",
            font=("Arial", 12)
        ).grid(row=1, column=0, pady=10)

        self.destination = ttk.Entry(
            form,
            width=35
        )

        self.destination.grid(row=1, column=1, padx=10)

        tk.Label(
            form,
            text="Algorithm",
            bg="white",
            font=("Arial", 12)
        ).grid(row=2, column=0, pady=10)

        self.algorithm = ttk.Combobox(
            form,
            values=["Dijkstra", "A*"],
            width=32
        )

        self.algorithm.current(0)

        self.algorithm.grid(row=2, column=1)

        ttk.Button(
            main,
            text="Find Route",
            command=self.find_route
        ).pack(pady=20)

        compare_frame = tk.Frame(
            main,
            bg="white",
            padx=20,
            pady=20
        )

        compare_frame.pack(pady=10)

        tk.Label(
            compare_frame,
            text="Algorithm Comparator",
            bg="white",
            font=("Arial", 14, "bold")
        ).pack()

        self.output = tk.Text(
            compare_frame,
            width=75,
            height=12,
            font=("Consolas", 10)
        )

        self.output.pack(pady=10)

        self.status = tk.Label(
            main,
            text="Ready",
            bg="#f1f5f9",
            fg="green",
            font=("Arial", 11)
        )

        self.status.pack()

    def find_route(self):

        src = self.source.get()
        dst = self.destination.get()

        if not src or not dst:

            messagebox.showerror(
                "Error",
                "Enter source and destination"
            )

            return

        self.status.config(text="Fetching Route...")

        route = fetch_route(src, dst)

        if not route:

            messagebox.showerror(
                "Error",
                "Could not fetch route"
            )

            self.status.config(text="Failed")

            return

        coords = route["points"]["coordinates"]

        G, start, goal = build_graph(coords)

        dijkstra_result = dijkstra(G, start, goal)

        astar_result = a_star(G, start, goal)

        selected = (
            dijkstra_result
            if self.algorithm.get() == "Dijkstra"
            else astar_result
        )

        comparison = f"""
================ ALGORITHM COMPARISON ================

DIJKSTRA ALGORITHM

Path Cost      : {dijkstra_result['cost']:.2f}
Visited Nodes  : {dijkstra_result['visited']}
Execution Time : {dijkstra_result['time']:.4f} ms


A* ALGORITHM

Path Cost      : {astar_result['cost']:.2f}
Visited Nodes  : {astar_result['visited']}
Execution Time : {astar_result['time']:.4f} ms

=======================================================
"""

        self.output.delete("1.0", tk.END)

        self.output.insert(
            tk.END,
            comparison
        )

        self.status.config(
            text=f"Route Found using {self.algorithm.get()}"
        )

        create_map(
            src,
            dst,
            route,
            self.algorithm.get()
        )

root = tk.Tk()

app = SmartTravelPlanner(root)

root.mainloop()