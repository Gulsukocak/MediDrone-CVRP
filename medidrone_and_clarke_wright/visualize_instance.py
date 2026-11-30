
import pandas as pd
import matplotlib.pyplot as plt

# Read clinic data
data = pd.read_csv("../data/medidrone_instance.csv")

# Separate European and Asian clinics
europe = data[data["side"] == "Europe"]
asia = data[data["side"] == "Asia"]

# Plot clinics
plt.figure(figsize=(10, 10))

plt.scatter(europe["x"], europe["y"],
            color="royalblue", label="Europe clinics")

plt.scatter(asia["x"], asia["y"],
            color="darkorange", label="Asia clinics")

# Plot depot
plt.scatter(500, 500, color="black",
            marker="*", s=250, label="Depot")

# Show Bosphorus boundary
plt.axvline(x=500, color="gray",
            linestyle="--", label="Bosphorus boundary")

plt.title("MediDrone Istanbul - Clinic Distribution")
plt.xlabel("X Coordinate")
plt.ylabel("Y Coordinate")

plt.xlim(0, 1000)
plt.ylim(0, 1000)
plt.grid(True, alpha=0.3)
plt.legend()
plt.axis("equal")

plt.savefig("../plots/medidrone_instance.png", dpi=300)
plt.show()
