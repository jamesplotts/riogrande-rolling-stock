# Rio Grande Rolling Stock

Denver & Rio Grande Western cars for Railroader 0.6, modelled from the railroad's own diagrams in the D&RGW Freight Car and Caboose Folio:

- **D&RGW 39000 Stock Car**: the 40 ft stock car the Rio Grande built in 1937 (39000-39099, diagram F-65). Slatted sides with outside posts and diagonal braces, V-braced slatted ends, a sliding slatted door, Murphy steel roof with running board, on Andrews trucks.
- **D&RGW 36000 Double Deck Stock Car**: built 1939-40 (36000-36099, diagram F-60). A permanent upper deck with upper and lower sliding doors, Murphy corrugated steel ends, on Bettendorf trucks.

Both come in the **Rio Grande** scheme: black, with the flying "Rio Grande" and "D & R G W" and the number in white on the lettering boards, after a photo of narrow gauge stock car 5706. Colours and the reporting mark can be changed in the Customize window. The game has no stock car type or livestock loads, so they are typed as boxcars (XM) and carry general freight.

## Install

Needs Preferences > Features > Experimental > *Allow Unsafe DLL Mods*. It stands alone; it doesn't need Rio Grande Liveries. Unzip into `Documents/Railroader/Mods`, restart, enable *Rio Grande Rolling Stock* under Mods.

## How it works

Each car rides on the game's 1937 AAR 40 ft boxcar for its couplers, on the trucks its diagram names. `RioGrandeStock.dll` switches the boxcar's own meshes off and fits the stock car body in their place, painted from the car's scheme. It keeps the boxcar's brake gear, which the game animates as the brakes apply and release, fitted to each car's truck centres. It also serves the lettering's pictures from `Images/` to the game's decals. `blender/stockcar.py` builds the bodies (`-- <out> single|double`); `tools/stockcar_def.py` writes `Definitions.json`.

## Licence

Code and models: MIT (LICENSE). Harmony: MIT (LICENSE-Harmony.txt).
