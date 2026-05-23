import googlemaps
import pandas as pd

# Load your key from the .env file
load_dotenv()
api_key = os.getenv("MAPS_API_KEY")
gmaps = googlemaps.Client(key=api_key)

# Your Top 10 list
restaurants = [
    "Mint Mark, 1874 E Washington Ave, Madison, WI 53704",
    "Lola's Hi/Lo Lounge, 617 N Sherman Ave, Madison, WI 53704",
    "Bar Corallini, 2004 Atwood Ave, Madison, WI 53704",
    "Beef Butter BBQ, 3001 N Sherman Ave, Madison, WI 53704",
    "Bierock, 2911 N Sherman Ave, Madison, WI 53704",
    "Alchemy Cafe, 1980 Atwood Ave, Madison, WI 53704",
    "Tip Top Tavern, 601 North St, Madison, WI 53704",
    "Monsoon Siam, 2326 Atwood Ave, Madison, WI 53704",
    "Ogden's North Street Diner, 560 North St, Madison, WI 53704",
    "Kingdom Restaurant, 1865 Northport Dr, Madison, WI 53704"
]

data = []
for name in restaurants:
    result = gmaps.geocode(name)
    if result:
        loc = result[0]['geometry']['location']
        data.append({'name': name, 'lat': loc['lat'], 'lng': loc['lng']})
        print(f"Resolved: {name}")

df = pd.DataFrame(data)
df.to_csv('madison_destinations.csv', index=False)
print("Saved madison_destinations.csv.")