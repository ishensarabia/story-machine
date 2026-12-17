--!nonstrict
-- story-machine set builder (runs in Studio's EDIT datamodel; pushed and called by sm/roblox_build.py).
--   Build.clear()                         remove SM_Set and every SM_* character model
--   Build.kit(kind, name, x, z)           build a prefab set into workspace.SM_Set.<name> with its origin at (x, 0, z)
--   Build.avatar(name, spec)              an R6 avatar from catalog ids: {hair, shirt, pants, skin = {r,g,b}, scale, start}
-- Kits face the camera along -Z: characters at a spot face -Z unless the spot says otherwise. Spots are invisible
-- parts (SM_Set/<name>/<Spot>); a character's feet go on the spot's top surface and it faces the spot's front.
-- Sitting spots ("...Seat", attribute SM_Seat) mark the seat surface at its back edge (the backrest, or where the
-- hips go): the shot runtime puts a sitting character's hips on it from the avatar's own sit measurements
-- (SM_SitH / SM_SitBack), at any size.

local Build = {}

local function part(parent, name, size, cf, color, mat, shape)
	local p = Instance.new(shape or "Part")
	p.Name = name
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = mat or Enum.Material.SmoothPlastic
	p.Anchored = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = parent
	return p
end

local function rgb(r, g, b)
	return Color3.fromRGB(r, g, b)
end

-- a spot: feet at (x, y, z) relative to the origin, facing yaw degrees (0 = -Z, 90 = -X, 180 = +Z)
local function spot(set, O, name, x, y, z, yaw)
	local p = part(set, name, Vector3.new(1.5, 0.2, 1.5), CFrame.new(O + Vector3.new(x, y - 0.1, z)) * CFrame.Angles(0, math.rad(yaw or 0), 0), rgb(255, 0, 255))
	p.Transparency = 1
	p.CanCollide = false
	p.CanQuery = false
	p:SetAttribute("SM_Spot", true)
	return p
end

local function seat(set, O, name, x, top, back, yaw)
	local p = spot(set, O, name, x, top, back, yaw)
	p:SetAttribute("SM_Seat", true)
	return p
end

local function ball(p)
	p.Shape = Enum.PartType.Ball
	return p
end

local function tree(parent, O, x, z, s)
	s = s or 1
	part(parent, "Trunk", Vector3.new(1.6, 9, 1.6) * s, CFrame.new(O + Vector3.new(x, 4.5 * s, z)), rgb(110, 76, 50), Enum.Material.Wood)
	for i, d in { { 0, 10, 0, 9 }, { 2.4, 8.4, 1.2, 6.5 }, { -2.2, 8.8, -1, 6.5 } } do
		ball(part(parent, "Leaves", Vector3.new(d[4], d[4], d[4]) * s, CFrame.new(O + Vector3.new(x + d[1] * s, d[2] * s, z + d[3] * s)),
			if i == 1 then rgb(84, 170, 72) else rgb(98, 186, 82)))
	end
end

local function bush(parent, O, x, z, color)
	ball(part(parent, "Bush", Vector3.new(4, 3.2, 4), CFrame.new(O + Vector3.new(x, 1.3, z)), color or rgb(76, 160, 70)))
end

local function flowers(parent, O, x, z, w)
	local cols = { rgb(255, 120, 150), rgb(255, 220, 90), rgb(180, 140, 255), rgb(255, 255, 255) }
	for i = 0, w - 1 do
		ball(part(parent, "Flower", Vector3.new(0.7, 0.7, 0.7), CFrame.new(O + Vector3.new(x + i * 1.1, 0.6, z + (i % 2) * 0.6)), cols[i % 4 + 1]))
	end
end

-- a gable house: front facade at z = fz facing -Z, body behind it
local function house(parent, O, x, fz, w, wall, roof, door)
	local h, d = 14, 18
	local m = Instance.new("Model")
	m.Name = "House"
	part(m, "Walls", Vector3.new(w, h, d), CFrame.new(O + Vector3.new(x, h / 2, fz + d / 2)), wall, Enum.Material.WoodPlanks)
	for _, dd in { -1, 1 } do
		local r = part(m, "Roof", Vector3.new(w + 2, 6, d / 2 + 1), CFrame.new(O + Vector3.new(x, h + 3, fz + d / 2 + dd * (d / 4 + 0.5))), roof, Enum.Material.Slate, "WedgePart")
		if dd == 1 then
			r.CFrame = r.CFrame * CFrame.Angles(0, math.pi, 0)
		end
	end
	part(m, "Door", Vector3.new(4, 7.5, 0.4), CFrame.new(O + Vector3.new(x, 1 + 3.75, fz - 0.2)), door, Enum.Material.Wood)
	part(m, "Knob", Vector3.new(0.4, 0.4, 0.4), CFrame.new(O + Vector3.new(x + 1.3, 4.6, fz - 0.5)), rgb(230, 200, 90), Enum.Material.Metal)
	for _, wx in { -w / 2 + 4.5, w / 2 - 4.5 } do
		part(m, "Window", Vector3.new(4.4, 4.4, 0.3), CFrame.new(O + Vector3.new(x + wx, 6, fz - 0.15)), rgb(170, 215, 245), Enum.Material.Glass)
		part(m, "Box", Vector3.new(4.8, 0.8, 0.9), CFrame.new(O + Vector3.new(x + wx, 3.4, fz - 0.6)), rgb(150, 100, 70), Enum.Material.Wood)
		flowers(m, O + Vector3.new(0, 3.3, 0), x + wx - 1.8, fz - 0.8, 4)
		part(m, "Window2", Vector3.new(4.4, 3.6, 0.3), CFrame.new(O + Vector3.new(x + wx, 11, fz - 0.15)), rgb(170, 215, 245), Enum.Material.Glass)
	end
	part(m, "Porch", Vector3.new(10, 1, 4), CFrame.new(O + Vector3.new(x, 0.5, fz - 2)), rgb(235, 228, 215), Enum.Material.Concrete)
	part(m, "Step", Vector3.new(6, 0.5, 1.5), CFrame.new(O + Vector3.new(x, 0.25, fz - 4.75)), rgb(225, 218, 205), Enum.Material.Concrete)
	m.Parent = parent
	return m
end

local function fence(parent, O, x0, x1, z, gapFrom, gapTo)
	local f = Instance.new("Model")
	f.Name = "Fence"
	local x = x0
	while x <= x1 do
		if not (gapFrom and x > gapFrom and x < gapTo) then
			part(f, "Picket", Vector3.new(0.5, 3, 0.3), CFrame.new(O + Vector3.new(x, 1.5, z)), rgb(250, 250, 248))
		end
		x += 1.2
	end
	for _, y in { 1, 2.2 } do
		part(f, "Rail", Vector3.new(gapFrom - x0, 0.3, 0.2), CFrame.new(O + Vector3.new((x0 + gapFrom) / 2, y, z + 0.2)), rgb(250, 250, 248))
		part(f, "Rail", Vector3.new(x1 - gapTo, 0.3, 0.2), CFrame.new(O + Vector3.new((gapTo + x1) / 2, y, z + 0.2)), rgb(250, 250, 248))
	end
	f.Parent = parent
end

local function bench(parent, O, x, z, yaw, name)
	local m = Instance.new("Model")
	m.Name = name
	local base = CFrame.new(O + Vector3.new(x, 0, z)) * CFrame.Angles(0, math.rad(yaw), 0)
	-- 8 wide: two R15 avatars sit side by side without their arms meeting
	part(m, "Seat", Vector3.new(8, 0.4, 2), base * CFrame.new(0, 2, 0), rgb(150, 100, 64), Enum.Material.Wood)
	part(m, "Back", Vector3.new(8, 2, 0.3), base * CFrame.new(0, 3.2, 0.9), rgb(150, 100, 64), Enum.Material.Wood)
	for _, lx in { -3.6, 3.6 } do
		part(m, "Leg", Vector3.new(0.3, 2, 1.8), base * CFrame.new(lx, 1, 0), rgb(60, 60, 64), Enum.Material.Metal)
	end
	m.Parent = parent
	return base
end

local KITS = {}

-- sunny suburban front yard: house at the back (+Z), yard, picket fence with a gate, sidewalk and street in front
function KITS.yard(set, O)
	part(set, "Grass", Vector3.new(220, 1, 160), CFrame.new(O + Vector3.new(0, -0.5, 20)), rgb(108, 182, 84), Enum.Material.Grass)
	part(set, "Sidewalk", Vector3.new(220, 0.3, 4), CFrame.new(O + Vector3.new(0, 0.15, -8)), rgb(205, 205, 200), Enum.Material.Concrete)
	part(set, "Street", Vector3.new(220, 0.2, 14), CFrame.new(O + Vector3.new(0, 0.1, -17)), rgb(70, 72, 78), Enum.Material.Asphalt)
	for sx = -100, 100, 10 do
		part(set, "Dash", Vector3.new(4, 0.05, 0.4), CFrame.new(O + Vector3.new(sx, 0.22, -17)), rgb(245, 220, 120))
	end
	part(set, "Path", Vector3.new(4, 0.15, 11), CFrame.new(O + Vector3.new(0, 0.08, 0)), rgb(220, 205, 180), Enum.Material.Concrete)
	house(set, O, 0, 12, 28, rgb(150, 200, 230), rgb(90, 70, 80), rgb(200, 60, 60))
	house(set, O, -44, 14, 24, rgb(245, 215, 160), rgb(120, 80, 60), rgb(70, 120, 180))
	house(set, O, 44, 14, 24, rgb(200, 230, 190), rgb(80, 80, 90), rgb(240, 200, 80))
	fence(set, O, -20, 20, -5.6, -2.6, 2.6)
	tree(set, O, -15, 2)
	tree(set, O, 24, 6, 1.1)
	bush(set, O, -8, 9)
	bush(set, O, 8, 9, rgb(90, 170, 80))
	flowers(set, O, -12, -4.4, 8)
	flowers(set, O, 4, -4.4, 8)
	part(set, "Mailbox", Vector3.new(1.2, 1.2, 2), CFrame.new(O + Vector3.new(6, 3.6, -6.6)), rgb(60, 110, 200), Enum.Material.Metal)
	part(set, "MailPost", Vector3.new(0.4, 3, 0.4), CFrame.new(O + Vector3.new(6, 1.5, -6.6)), rgb(120, 90, 60), Enum.Material.Wood)
	local car = Instance.new("Model")
	car.Name = "Car"
	part(car, "Body", Vector3.new(11, 2.4, 5), CFrame.new(O + Vector3.new(-14, 1.9, -13)), rgb(235, 90, 70))
	part(car, "Cabin", Vector3.new(6, 2, 4.6), CFrame.new(O + Vector3.new(-14.5, 4, -13)), rgb(160, 210, 240), Enum.Material.Glass)
	for _, wx in { -18, -10 } do
		for _, wz in { -15.4, -10.6 } do
			local w = part(car, "Wheel", Vector3.new(0.8, 2.4, 2.4), CFrame.new(O + Vector3.new(wx, 1.2, wz)) * CFrame.Angles(0, math.rad(90), 0), rgb(30, 30, 32))
			w.Shape = Enum.PartType.Cylinder
		end
	end
	car.Parent = set
	spot(set, O, "Porch", 0, 1, 9.5, 0)
	spot(set, O, "PorchLeft", -3, 1, 10.5, 0)
	spot(set, O, "PorchRight", 3, 1, 10.5, 0)
	spot(set, O, "Yard", 0, 0, 2, 0)
	spot(set, O, "YardLeft", -8, 0, 1, 0)
	spot(set, O, "YardRight", 8, 0, 1, 0)
	spot(set, O, "Gate", 0, 0, -4, 0)
	spot(set, O, "Sidewalk", 0, 0.3, -8, 0)
	spot(set, O, "SidewalkLeft", -10, 0.3, -8, 90)
	spot(set, O, "SidewalkRight", 10, 0.3, -8, -90)
	spot(set, O, "Street", 0, 0.2, -14, 0)
	spot(set, O, "CarDoor", -11, 0.2, -9.6, 90)
	spot(set, O, "Mailbox", 6, 0.3, -8.6, 180)
	spot(set, O, "TreeShade", -12, 0, 3, -30)
end

-- park: lawn, paths, benches, trees, a pond, a swing set
function KITS.park(set, O)
	part(set, "Grass", Vector3.new(220, 1, 220), CFrame.new(O + Vector3.new(0, -0.5, 0)), rgb(112, 188, 86), Enum.Material.Grass)
	part(set, "Path", Vector3.new(6, 0.15, 120), CFrame.new(O + Vector3.new(0, 0.08, 10)), rgb(225, 210, 175), Enum.Material.Sand)
	part(set, "Path2", Vector3.new(80, 0.15, 6), CFrame.new(O + Vector3.new(0, 0.08, 8)), rgb(225, 210, 175), Enum.Material.Sand)
	local pond = part(set, "Pond", Vector3.new(0.6, 22, 30), CFrame.new(O + Vector3.new(-26, 0.05, 26)) * CFrame.Angles(0, 0, math.rad(90)), rgb(90, 170, 230), Enum.Material.Glass)
	pond.Shape = Enum.PartType.Cylinder
	pond.Transparency = 0.15
	local b1 = bench(set, O, 6, 2, 0, "Bench1")
	local b2 = bench(set, O, -6, 14, 180, "Bench2")
	for _, t in { { -18, -6 }, { 18, -4, 1.2 }, { 22, 20 }, { -12, 40, 1.3 }, { 14, 42 }, { -36, 2, 1.1 }, { 36, 30, 1.2 } } do
		tree(set, O, t[1], t[2], t[3])
	end
	for _, b in { { 10, -2 }, { -10, 6 }, { 9, 18 }, { -9, 20 } } do
		bush(set, O, b[1], b[2])
	end
	flowers(set, O, -14, 10, 9)
	flowers(set, O, 6, 12, 9)
	local sw = Instance.new("Model")
	sw.Name = "Swings"
	for _, sx in { 16, 26 } do
		for _, dz in { -1.5, 1.5 } do
			part(sw, "Post", Vector3.new(0.5, 10, 0.5), CFrame.new(O + Vector3.new(sx, 5, 10 + dz)) * CFrame.Angles(math.rad(dz * 6), 0, 0), rgb(230, 80, 80), Enum.Material.Metal)
		end
	end
	part(sw, "Bar", Vector3.new(10.5, 0.5, 0.5), CFrame.new(O + Vector3.new(21, 9.8, 10)), rgb(230, 80, 80), Enum.Material.Metal)
	for _, sx in { 19, 23 } do
		part(sw, "Rope", Vector3.new(0.15, 7, 0.15), CFrame.new(O + Vector3.new(sx - 0.9, 6.3, 10)), rgb(60, 60, 60))
		part(sw, "Rope", Vector3.new(0.15, 7, 0.15), CFrame.new(O + Vector3.new(sx + 0.9, 6.3, 10)), rgb(60, 60, 60))
		part(sw, "SwingSeat", Vector3.new(2.2, 0.3, 1.2), CFrame.new(O + Vector3.new(sx, 2.8, 10)), rgb(250, 210, 80))
	end
	sw.Parent = set
	spot(set, O, "Center", 0, 0, 8, 0)
	spot(set, O, "PathNear", 0, 0, -6, 0)
	spot(set, O, "PathFar", 0, 0, 30, 0)
	spot(set, O, "Lawn", -10, 0, -2, 0)
	spot(set, O, "LawnRight", 12, 0, 0, 0)
	spot(set, O, "Pond", -14, 0, 20, 90)
	-- seat top 2.2, backrest front face 0.75 behind the bench centre
	local s1, s2, s3 = b1 * CFrame.new(-2, 0, 0.75), b1 * CFrame.new(2, 0, 0.75), b2 * CFrame.new(0, 0, 0.75)
	seat(set, Vector3.zero, "Bench1SeatL", s1.X, 2.2, s1.Z, 0)
	seat(set, Vector3.zero, "Bench1SeatR", s2.X, 2.2, s2.Z, 0)
	seat(set, Vector3.zero, "Bench2Seat", s3.X, 2.2, s3.Z, 180)
	seat(set, O, "Swing1Seat", 19, 2.95, 10.6, 0) -- swing seat top 2.95, back edge z 10.6
	seat(set, O, "Swing2Seat", 23, 2.95, 10.6, 0)
end

-- bedroom: open front (camera side), window in the back wall, bed, desk, rug
function KITS.bedroom(set, O)
	local W, D, H = 26, 22, 12
	part(set, "Floor", Vector3.new(W, 1, D), CFrame.new(O + Vector3.new(0, -0.5, 0)), rgb(196, 150, 105), Enum.Material.WoodPlanks)
	part(set, "Outside", Vector3.new(300, 1, 300), CFrame.new(O + Vector3.new(0, -1.2, 0)), rgb(108, 182, 84), Enum.Material.Grass)
	local wall = rgb(255, 214, 220)
	part(set, "WallBackL", Vector3.new(8, H, 1), CFrame.new(O + Vector3.new(-9, H / 2, D / 2)), wall)
	part(set, "WallBackR", Vector3.new(8, H, 1), CFrame.new(O + Vector3.new(9, H / 2, D / 2)), wall)
	part(set, "WallBackLow", Vector3.new(10, 4, 1), CFrame.new(O + Vector3.new(0, 2, D / 2)), wall)
	part(set, "WallBackTop", Vector3.new(10, 3, 1), CFrame.new(O + Vector3.new(0, H - 1.5, D / 2)), wall)
	part(set, "Window", Vector3.new(10, 5, 0.2), CFrame.new(O + Vector3.new(0, 6.5, D / 2)), rgb(190, 230, 255), Enum.Material.Glass).Transparency = 0.5
	part(set, "WallL", Vector3.new(1, H, D), CFrame.new(O + Vector3.new(-W / 2, H / 2, 0)), wall)
	part(set, "WallR", Vector3.new(1, H, D), CFrame.new(O + Vector3.new(W / 2, H / 2, 0)), wall)
	part(set, "BedFrame", Vector3.new(7, 2, 10), CFrame.new(O + Vector3.new(-8, 1, 5)), rgb(170, 120, 80), Enum.Material.Wood)
	part(set, "Mattress", Vector3.new(6.6, 1, 9.6), CFrame.new(O + Vector3.new(-8, 2.5, 5)), rgb(130, 180, 240), Enum.Material.Fabric)
	part(set, "Pillow", Vector3.new(5, 0.8, 2), CFrame.new(O + Vector3.new(-8, 3.3, 8.8)), rgb(250, 250, 250), Enum.Material.Fabric)
	part(set, "Headboard", Vector3.new(7, 5, 0.6), CFrame.new(O + Vector3.new(-8, 2.5, 10.2)), rgb(170, 120, 80), Enum.Material.Wood)
	part(set, "Desk", Vector3.new(7, 0.5, 3.5), CFrame.new(O + Vector3.new(8, 3.5, 8.5)), rgb(240, 240, 235))
	for _, lx in { 5, 11 } do
		part(set, "DeskLeg", Vector3.new(0.4, 3.5, 3), CFrame.new(O + Vector3.new(lx, 1.75, 8.5)), rgb(240, 240, 235))
	end
	part(set, "Laptop", Vector3.new(2.4, 0.2, 1.6), CFrame.new(O + Vector3.new(8, 3.85, 8.6)), rgb(60, 60, 66), Enum.Material.Metal)
	part(set, "ChairSeat", Vector3.new(2.6, 0.4, 2.6), CFrame.new(O + Vector3.new(8, 2, 5.6)), rgb(90, 150, 220))
	part(set, "ChairLeg", Vector3.new(0.4, 2, 0.4), CFrame.new(O + Vector3.new(8, 1, 5.6)), rgb(60, 60, 64), Enum.Material.Metal)
	local rug = part(set, "Rug", Vector3.new(0.2, 10, 10), CFrame.new(O + Vector3.new(0, 0.1, 0)) * CFrame.Angles(0, 0, math.rad(90)), rgb(250, 190, 90), Enum.Material.Fabric)
	rug.Shape = Enum.PartType.Cylinder
	part(set, "Poster", Vector3.new(4, 5, 0.1), CFrame.new(O + Vector3.new(W / 2 - 0.6, 7, 2)) * CFrame.Angles(0, math.rad(90), 0), rgb(120, 200, 180))
	part(set, "Shelf", Vector3.new(0.8, 0.3, 6), CFrame.new(O + Vector3.new(-W / 2 + 0.9, 7, -3)), rgb(240, 240, 235))
	for i, c in { rgb(230, 80, 80), rgb(80, 140, 230), rgb(250, 210, 80) } do
		part(set, "Book", Vector3.new(0.6, 1.4, 0.5), CFrame.new(O + Vector3.new(-W / 2 + 0.9, 7.85, -5 + i * 0.7)), c)
	end
	local lamp = part(set, "CeilingLamp", Vector3.new(3, 0.4, 3), CFrame.new(O + Vector3.new(0, H - 0.2, 0)), rgb(255, 245, 220), Enum.Material.Neon)
	local pl = Instance.new("PointLight")
	pl.Range, pl.Brightness, pl.Color = 26, 1.2, rgb(255, 238, 210)
	pl.Parent = lamp
	spot(set, O, "Center", 0, 0, 0, 0)
	seat(set, O, "BedSeat", -8, 3, 2.4, 0) -- on the mattress edge, knees over the front
	spot(set, O, "BedSide", -3.5, 0, 4, 90)
	seat(set, O, "DeskSeat", 8, 2.2, 4.3, 180) -- chair top 2.2, back edge z 4.3
	spot(set, O, "Window", 0, 0, 8.5, 180)
	spot(set, O, "Door", 9, 0, -6, 0)
end

-- classroom: board on the back wall, two rows of desks facing it, teacher's desk
function KITS.classroom(set, O)
	local W, D, H = 40, 32, 14
	part(set, "Floor", Vector3.new(W, 1, D), CFrame.new(O + Vector3.new(0, -0.5, 0)), rgb(214, 196, 170), Enum.Material.WoodPlanks)
	part(set, "Outside", Vector3.new(300, 1, 300), CFrame.new(O + Vector3.new(0, -1.2, 0)), rgb(108, 182, 84), Enum.Material.Grass)
	local wall = rgb(240, 236, 210)
	part(set, "WallBack", Vector3.new(W, H, 1), CFrame.new(O + Vector3.new(0, H / 2, D / 2)), wall)
	part(set, "Board", Vector3.new(18, 6, 0.3), CFrame.new(O + Vector3.new(0, 7, D / 2 - 0.6)), rgb(46, 90, 66), Enum.Material.Slate)
	part(set, "BoardFrame", Vector3.new(19, 0.5, 0.6), CFrame.new(O + Vector3.new(0, 3.8, D / 2 - 0.8)), rgb(170, 120, 80), Enum.Material.Wood)
	part(set, "WallL", Vector3.new(1, H, D), CFrame.new(O + Vector3.new(-W / 2, H / 2, 0)), wall)
	part(set, "WallRLow", Vector3.new(1, 4, D), CFrame.new(O + Vector3.new(W / 2, 2, 0)), wall)
	part(set, "WallRTop", Vector3.new(1, 3, D), CFrame.new(O + Vector3.new(W / 2, H - 1.5, 0)), wall)
	part(set, "Windows", Vector3.new(0.2, 7, D), CFrame.new(O + Vector3.new(W / 2, 7.5, 0)), rgb(190, 230, 255), Enum.Material.Glass).Transparency = 0.5
	part(set, "Clock", Vector3.new(0.3, 2, 2), CFrame.new(O + Vector3.new(-W / 2 + 0.6, 10, 0)), rgb(250, 250, 250))
	part(set, "TeacherDesk", Vector3.new(8, 3.5, 3.5), CFrame.new(O + Vector3.new(-10, 1.75, 11)), rgb(150, 100, 64), Enum.Material.Wood)
	ball(part(set, "Apple", Vector3.new(0.8, 0.8, 0.8), CFrame.new(O + Vector3.new(-8, 3.9, 11)), rgb(220, 40, 40)))
	local n = 0
	for _, row in { 2, -6 } do
		for _, col in { -10, 0, 10 } do
			n += 1
			part(set, "Desk" .. n, Vector3.new(4.5, 0.4, 3), CFrame.new(O + Vector3.new(col, 3.2, row + 1.8)), rgb(235, 225, 200), Enum.Material.Wood)
			part(set, "DeskLeg" .. n, Vector3.new(3.8, 3, 0.3), CFrame.new(O + Vector3.new(col, 1.5, row + 3)), rgb(80, 80, 86), Enum.Material.Metal)
			part(set, "Chair" .. n, Vector3.new(2.4, 0.4, 2.4), CFrame.new(O + Vector3.new(col, 2, row - 0.6)), rgb(80, 140, 220))
			part(set, "ChairBack" .. n, Vector3.new(2.4, 2.4, 0.3), CFrame.new(O + Vector3.new(col, 3.4, row - 1.8)), rgb(80, 140, 220))
			seat(set, O, "Desk" .. n .. "Seat", col, 2.2, row - 1.65, 180) -- against the chair back
		end
	end
	local lamp = part(set, "CeilingLamp", Vector3.new(12, 0.4, 2), CFrame.new(O + Vector3.new(0, H - 0.2, 0)), rgb(255, 250, 235), Enum.Material.Neon)
	local pl = Instance.new("PointLight")
	pl.Range, pl.Brightness, pl.Color = 34, 1.1, rgb(255, 245, 225)
	pl.Parent = lamp
	spot(set, O, "Teacher", 0, 0, 12, 0)
	spot(set, O, "Front", 0, 0, 8, 0)
	spot(set, O, "Aisle", 5, 0, -2, 180)
	spot(set, O, "Door", -14, 0, -12, 0)
end

-- a framed window on a wall whose front face is at z = fz (facing -Z). Each layer sits in front of the last, so no
-- two faces share a plane.
local function schoolWindow(parent, O, x, y, fz, w, h)
	local trim, stone = rgb(246, 244, 236), rgb(214, 205, 186)
	part(parent, "Frame", Vector3.new(w, h, 0.4), CFrame.new(O + Vector3.new(x, y, fz - 0.1)), trim)
	part(parent, "Pane", Vector3.new(w - 0.7, h - 0.7, 0.2), CFrame.new(O + Vector3.new(x, y, fz - 0.35)), rgb(96, 148, 190), Enum.Material.Glass)
	part(parent, "MullionV", Vector3.new(0.22, h - 0.6, 0.15), CFrame.new(O + Vector3.new(x, y, fz - 0.5)), trim)
	part(parent, "MullionH", Vector3.new(w - 0.6, 0.22, 0.15), CFrame.new(O + Vector3.new(x, y + h * 0.18, fz - 0.52)), trim)
	part(parent, "Sill", Vector3.new(w + 0.8, 0.45, 1), CFrame.new(O + Vector3.new(x, y - h / 2 - 0.2, fz - 0.4)), stone, Enum.Material.Concrete)
	part(parent, "Lintel", Vector3.new(w + 0.6, 0.7, 0.7), CFrame.new(O + Vector3.new(x, y + h / 2 + 0.35, fz - 0.25)), stone, Enum.Material.Concrete)
end

-- lettering on a part's front (-Z) face
local function lettering(p: BasePart, text: string, color: Color3)
	local gui = Instance.new("SurfaceGui")
	gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 40
	gui.LightInfluence = 1
	local t = Instance.new("TextLabel")
	t.Size = UDim2.fromScale(0.94, 0.8)
	t.Position = UDim2.fromScale(0.03, 0.1)
	t.BackgroundTransparency = 1
	t.Text = text
	t.TextScaled = true
	t.Font = Enum.Font.FredokaOne
	t.TextColor3 = color
	t.Parent = gui
	gui.Parent = p
end

-- a disc facing the camera (cylinder axis turned onto Z)
local function disc(parent, name, O, x, y, z, d, thick, color, mat)
	local p = part(parent, name, Vector3.new(thick, d, d), CFrame.new(O + Vector3.new(x, y, z)) * CFrame.Angles(0, math.rad(90), 0), color, mat)
	p.Shape = Enum.PartType.Cylinder
	return p
end

local function schoolBuilding(set, O)
	local m = Instance.new("Model")
	m.Name = "School"
	local brick, brickDark = rgb(214, 112, 82), rgb(184, 92, 70)
	local stone, roof = rgb(222, 214, 196), rgb(70, 74, 92)
	-- main block (front at z = 26) and two wings set a little back (front at z = 28)
	part(m, "Main", Vector3.new(40, 23, 14), CFrame.new(O + Vector3.new(0, 11.5, 33)), brick, Enum.Material.Brick)
	for _, side in { -1, 1 } do
		part(m, "Wing", Vector3.new(30, 20, 12), CFrame.new(O + Vector3.new(side * 35, 10, 34)), brickDark, Enum.Material.Brick)
		part(m, "WingPlinth", Vector3.new(30.4, 2, 0.6), CFrame.new(O + Vector3.new(side * 35, 1, 27.9)), stone, Enum.Material.Concrete)
		part(m, "WingBand", Vector3.new(30.4, 0.6, 0.6), CFrame.new(O + Vector3.new(side * 35, 10.4, 27.9)), stone, Enum.Material.Concrete)
		part(m, "WingCornice", Vector3.new(31, 1.4, 13), CFrame.new(O + Vector3.new(side * 35.2, 20.6, 33.8)), stone, Enum.Material.Concrete)
		for _, wx in { 24.5, 31.5, 38.5, 45.5 } do
			for _, wy in { 6, 15 } do
				schoolWindow(m, O, side * wx, wy, 28, 4.6, 6)
			end
		end
		-- brick pilasters framing the main block
		part(m, "Pilaster", Vector3.new(1.8, 23, 1), CFrame.new(O + Vector3.new(side * 19.3, 11.5, 25.7)), brickDark, Enum.Material.Brick)
		part(m, "Pilaster", Vector3.new(1.4, 23, 0.9), CFrame.new(O + Vector3.new(side * 7.6, 11.5, 25.75)), brickDark, Enum.Material.Brick)
		for _, wx in { 11, 16 } do
			for _, wy in { 6.6, 16.4 } do
				schoolWindow(m, O, side * wx, wy, 26, 3.8, 6.4)
			end
		end
		part(m, "Plinth", Vector3.new(12, 2.2, 0.6), CFrame.new(O + Vector3.new(side * 14, 1.1, 25.8)), stone, Enum.Material.Concrete)
		part(m, "Band", Vector3.new(12, 0.6, 0.6), CFrame.new(O + Vector3.new(side * 14, 11.4, 25.8)), stone, Enum.Material.Concrete)
	end
	part(m, "Cornice", Vector3.new(42, 1.6, 16), CFrame.new(O + Vector3.new(0, 23.6, 33)), stone, Enum.Material.Concrete)
	-- upper windows over the door
	for _, wx in { -4, 0, 4 } do
		schoolWindow(m, O, wx, 17.4, 26, 3.2, 5.4)
	end
	-- clock gable
	part(m, "Gable", Vector3.new(13, 8, 3), CFrame.new(O + Vector3.new(0, 28.4, 27)), brick, Enum.Material.Brick)
	for _, side in { -1, 1 } do
		local r = part(m, "GableRoof", Vector3.new(4, 3.6, 7.4), CFrame.new(O + Vector3.new(side * 3.7, 34.2, 27)) * CFrame.Angles(0, math.rad(side * -90), 0), roof, Enum.Material.Slate, "WedgePart")
		r.CanCollide = false
	end
	disc(m, "ClockRim", O, 0, 28.6, 25.4, 6.6, 0.4, rgb(48, 44, 56))
	disc(m, "ClockFace", O, 0, 28.6, 25.15, 5.8, 0.2, rgb(250, 248, 238))
	for i = 0, 11 do
		local a = math.rad(i * 30)
		part(m, "Tick", Vector3.new(0.18, if i % 3 == 0 then 0.7 else 0.4, 0.1),
			CFrame.new(O + Vector3.new(math.sin(a) * 2.4, 28.6 + math.cos(a) * 2.4, 25)) * CFrame.Angles(0, 0, -a), rgb(48, 44, 56))
	end
	-- 8 o'clock, seen from -Z (screen right is -X)
	for _, hand in { { 240, 1.5, 0.3, 24.92 }, { 0, 2.2, 0.2, 24.85 } } do
		local a = math.rad(-hand[1])
		part(m, "Hand", Vector3.new(hand[3], hand[2], 0.08),
			CFrame.new(O + Vector3.new(math.sin(a) * hand[2] / 2, 28.6 + math.cos(a) * hand[2] / 2, hand[4])) * CFrame.Angles(0, 0, -a), rgb(40, 36, 48))
	end
	-- name board
	local sign = part(m, "Sign", Vector3.new(13.4, 2.2, 0.5), CFrame.new(O + Vector3.new(0, 13.1, 25.4)), rgb(36, 74, 96))
	lettering(sign, "MAPLE HILL SCHOOL", rgb(252, 240, 200))
	-- entrance: landing with steps, double doors, canopy on two columns
	local doorC = rgb(34, 96, 100)
	part(m, "DoorFrame", Vector3.new(9.6, 9.4, 0.5), CFrame.new(O + Vector3.new(0, 6.2, 25.8)), stone, Enum.Material.Concrete)
	for _, side in { -1, 1 } do
		part(m, "Door", Vector3.new(4, 8.4, 0.4), CFrame.new(O + Vector3.new(side * 2.1, 5.7, 25.45)), doorC, Enum.Material.Wood)
		part(m, "DoorPane", Vector3.new(2.6, 3.6, 0.15), CFrame.new(O + Vector3.new(side * 2.1, 7.2, 25.18)), rgb(130, 180, 214), Enum.Material.Glass)
		part(m, "Handle", Vector3.new(0.3, 1.2, 0.3), CFrame.new(O + Vector3.new(side * 0.55, 5, 25.05)), rgb(230, 196, 90), Enum.Material.Metal)
		part(m, "Column", Vector3.new(0.9, 9.4, 0.9), CFrame.new(O + Vector3.new(side * 6, 6.2, 20.6)), rgb(246, 244, 236))
		part(m, "Rail", Vector3.new(0.3, 0.3, 5), CFrame.new(O + Vector3.new(side * 6.6, 4, 17.4)) * CFrame.Angles(math.rad(-15), 0, 0), rgb(60, 62, 70), Enum.Material.Metal)
	end
	part(m, "Canopy", Vector3.new(15, 0.9, 7), CFrame.new(O + Vector3.new(0, 11.35, 22.6)), rgb(36, 74, 96))
	part(m, "Landing", Vector3.new(14, 1.5, 6), CFrame.new(O + Vector3.new(0, 0.75, 23)), stone, Enum.Material.Concrete)
	part(m, "Step", Vector3.new(14, 1, 1.4), CFrame.new(O + Vector3.new(0, 0.5, 19.3)), stone, Enum.Material.Concrete)
	part(m, "Step", Vector3.new(14, 0.5, 1.4), CFrame.new(O + Vector3.new(0, 0.25, 17.9)), stone, Enum.Material.Concrete)
	m.Parent = set
end

-- a yellow school bus, nose towards -X, its door side towards the camera (-Z). x0 = front bumper, z = its middle.
local function schoolBus(set, O, x0, z)
	local m = Instance.new("Model")
	m.Name = "Bus"
	local yellow, black, glass = rgb(250, 190, 30), rgb(30, 30, 34), rgb(80, 120, 160)
	local function at(x, y, dz)
		return CFrame.new(O + Vector3.new(x0 + x, y, z + dz))
	end
	local front = -3.5 -- the door side
	part(m, "Hood", Vector3.new(3.6, 3, 6), at(2.2, 3.4, 0), yellow)
	part(m, "Grille", Vector3.new(0.3, 2, 3.4), at(0.3, 3.2, 0), black, Enum.Material.Metal)
	part(m, "Body", Vector3.new(20, 4, 7), at(14, 3.9, 0), yellow)
	part(m, "Upper", Vector3.new(20, 3, 6.8), at(14, 7.35, 0), yellow)
	part(m, "Roof", Vector3.new(19.4, 0.7, 6.2), at(14, 9.2, 0), rgb(246, 238, 210))
	part(m, "Windshield", Vector3.new(0.2, 2.5, 5.8), at(3.85, 7.3, 0), glass, Enum.Material.Glass)
	for i = 0, 5 do
		part(m, "Window", Vector3.new(2.3, 2.2, 0.15), at(10 + i * 2.65, 7.35, front + 0.05), glass, Enum.Material.Glass)
	end
	part(m, "DoorFrame", Vector3.new(2.8, 6.4, 0.2), at(6.4, 5.2, front - 0.02), black)
	for _, dx in { -0.62, 0.62 } do
		part(m, "DoorGlass", Vector3.new(1.05, 5.6, 0.15), at(6.4 + dx, 5.35, front - 0.16), glass, Enum.Material.Glass)
	end
	for _, y in { 3.2, 5.5 } do
		part(m, "Stripe", Vector3.new(15.6, 0.35, 0.15), at(16, y, front - 0.06), black)
	end
	local board = part(m, "Board", Vector3.new(8, 0.9, 0.2), at(15, 9, front + 0.15), yellow)
	lettering(board, "SCHOOL BUS", black)
	part(m, "StopArm", Vector3.new(1.6, 1.6, 0.2), at(9, 4.4, front - 0.2), rgb(210, 44, 40))
	for _, wx in { 3, 20 } do
		for _, wz in { front + 0.3, -front - 0.3 } do
			disc(m, "Tyre", O, x0 + wx, 1.6, z + wz, 3.2, 1.1, black)
			disc(m, "Hub", O, x0 + wx, 1.6, z + wz + (if wz < 0 then -0.6 else 0.6), 1.4, 0.2, rgb(200, 204, 210), Enum.Material.Metal)
		end
		part(m, "Arch", Vector3.new(4, 0.5, 0.3), at(wx, 3.4, front - 0.35), black)
	end
	part(m, "BumperF", Vector3.new(0.8, 0.9, 7.2), at(0.2, 1.9, 0), black, Enum.Material.Metal)
	part(m, "BumperR", Vector3.new(0.8, 0.9, 7.2), at(24.2, 1.9, 0), black, Enum.Material.Metal)
	for _, dz in { -2.2, 2.2 } do
		part(m, "Headlight", Vector3.new(0.3, 0.8, 0.8), at(0.3, 3.6, dz), rgb(255, 248, 210), Enum.Material.Neon)
	end
	part(m, "Mirror", Vector3.new(0.4, 1.4, 0.8), at(2, 6, front - 0.6), black)
	part(m, "MirrorArm", Vector3.new(0.2, 0.2, 1.6), at(2, 5.4, front + 0.2), black, Enum.Material.Metal)
	m.Parent = set
end

-- outside a school's front: the building at the back, a paved forecourt, the bus lane on the right, street in front
function KITS.school(set, O)
	part(set, "Grass", Vector3.new(220, 1, 200), CFrame.new(O + Vector3.new(0, -0.5, 20)), rgb(108, 182, 84), Enum.Material.Grass)
	part(set, "Forecourt", Vector3.new(34, 0.15, 36), CFrame.new(O + Vector3.new(-1, 0.075, 8)), rgb(200, 192, 180), Enum.Material.Cobblestone)
	part(set, "BusLane", Vector3.new(44, 0.12, 20), CFrame.new(O + Vector3.new(38, 0.06, 10)), rgb(84, 86, 94), Enum.Material.Asphalt)
	part(set, "Kerb", Vector3.new(0.6, 0.35, 20), CFrame.new(O + Vector3.new(16.3, 0.175, 10)), rgb(230, 226, 214), Enum.Material.Concrete)
	part(set, "Sidewalk", Vector3.new(220, 0.3, 5), CFrame.new(O + Vector3.new(0, 0.15, -12.5)), rgb(205, 205, 200), Enum.Material.Concrete)
	part(set, "Street", Vector3.new(220, 0.2, 14), CFrame.new(O + Vector3.new(0, 0.1, -22)), rgb(70, 72, 78), Enum.Material.Asphalt)
	for sx = -100, 100, 10 do
		part(set, "Dash", Vector3.new(4, 0.05, 0.4), CFrame.new(O + Vector3.new(sx, 0.22, -22)), rgb(245, 220, 120))
	end
	schoolBuilding(set, O)
	schoolBus(set, O, 18, 14)
	-- planting along the walls
	for _, x in { -46, -40, -34, -28, -22, -16, -11, 11, 16 } do
		bush(set, O, x, 24.5, if x % 4 == 0 then rgb(76, 160, 70) else rgb(92, 174, 78))
	end
	flowers(set, O, -17, 21.5, 8)
	flowers(set, O, 9, 21.5, 7)
	for _, t in { { -30, 8, 1.2 }, { -44, -2, 1 }, { -58, 24, 1.4 }, { 62, 20, 1.3 }, { -26, 48, 2 }, { 24, 50, 2.2 }, { 54, 46, 1.8 }, { -52, 50, 1.9 } } do
		tree(set, O, t[1], t[2], t[3])
	end
	-- flagpole
	part(set, "Flagpole", Vector3.new(0.45, 24, 0.45), CFrame.new(O + Vector3.new(-16, 12, 12)), rgb(214, 218, 224), Enum.Material.Metal)
	ball(part(set, "FlagBall", Vector3.new(0.9, 0.9, 0.9), CFrame.new(O + Vector3.new(-16, 24.4, 12)), rgb(236, 198, 80), Enum.Material.Metal))
	part(set, "Flag", Vector3.new(5, 3, 0.15), CFrame.new(O + Vector3.new(-13.3, 22.2, 12)), rgb(54, 122, 150), Enum.Material.Fabric)
	part(set, "FlagStripe", Vector3.new(5, 0.8, 0.2), CFrame.new(O + Vector3.new(-13.3, 22.2, 12)), rgb(250, 214, 90), Enum.Material.Fabric)
	-- bench against the planting, bike rack, bin
	local b = bench(set, O, -12, 17, 0, "Bench")
	for i = 0, 4 do
		part(set, "RackPost", Vector3.new(0.25, 2.2, 2), CFrame.new(O + Vector3.new(-26 + i * 1.4, 1.1, 19)), rgb(90, 96, 110), Enum.Material.Metal)
	end
	part(set, "Bin", Vector3.new(1.6, 2.6, 1.6), CFrame.new(O + Vector3.new(12.5, 1.45, 19)), rgb(46, 110, 80), Enum.Material.Metal)
	spot(set, O, "Steps", 0, 1.5, 21.5, 0)
	spot(set, O, "Center", 0, 0.15, 7, 0)
	spot(set, O, "Left", -6, 0.15, 9, 0)
	spot(set, O, "Right", 6, 0.15, 9, 0)
	spot(set, O, "Walk", 0, 0.15, -6, 0)
	spot(set, O, "Sidewalk", 0, 0.3, -12.5, 0)
	spot(set, O, "Wall", -13, 0.15, 11, 0)
	spot(set, O, "Flagpole", -13, 0.15, 6, 0)
	spot(set, O, "BusDoor", 24, 0.12, 7, 0)
	spot(set, O, "BusRear", 35, 0.12, 6, 0)
	local s1, s2 = b * CFrame.new(-2, 0, 0.75), b * CFrame.new(2, 0, 0.75)
	seat(set, Vector3.zero, "BenchSeatL", s1.X, 2.2, s1.Z, 0)
	seat(set, Vector3.zero, "BenchSeatR", s2.X, 2.2, s2.Z, 0)
end

function Build.clear()
	local set = workspace:FindFirstChild("SM_Set")
	if set then
		set:Destroy()
	end
	for _, c in workspace:GetChildren() do
		if c:IsA("Model") and string.sub(c.Name, 1, 3) == "SM_" then
			c:Destroy()
		end
	end
	return "cleared"
end

function Build.kit(kind: string, name: string, x: number, z: number)
	local f = KITS[kind]
	assert(f, "unknown set kit " .. kind)
	local root = workspace:FindFirstChild("SM_Set")
	if not root then
		root = Instance.new("Folder")
		root.Name = "SM_Set"
		root.Parent = workspace
	end
	local old = root:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	local set = Instance.new("Model")
	set.Name = name
	f(set, Vector3.new(x, 0, z))
	set.Parent = root
	local spots = {}
	for _, p in set:GetChildren() do
		if p:GetAttribute("SM_Spot") then
			table.insert(spots, p.Name)
		end
	end
	table.sort(spots)
	return table.concat(spots, ",")
end

-- Can this Creator Store model be used in a set? "ok <parts> <w>x<h>x<d>" or the reason it can't.
function Build.probe(id: number): string
	local ok, got = pcall(function()
		return game:GetObjects("rbxassetid://" .. tostring(id))
	end)
	if not ok then
		return "won't load: " .. string.sub(tostring(got), 1, 80)
	end
	local holder = Instance.new("Model")
	for _, o in got do
		o.Parent = holder
	end
	local parts = 0
	for _, d in holder:GetDescendants() do
		if d:IsA("BasePart") then
			parts += 1
		elseif d:IsA("Humanoid") then
			holder:Destroy()
			return "is a character"
		end
	end
	local size = if parts > 0 then select(2, holder:GetBoundingBox()) else Vector3.zero
	holder:Destroy()
	if parts == 0 then
		return "has no parts"
	elseif parts > 2500 then
		return "too heavy (" .. parts .. " parts)"
	end
	return string.format("ok %d %.0fx%.0fx%.0f", parts, size.X, size.Y, size.Z)
end

-- A set made from Creator Store (Toolbox) models. spec = {
--   ground = {{size = {x,y,z}, at = {x,y,z}, color = {r,g,b}, material = "Sand", transparency = 0}},
--   models = {{id = 123, at = {x,y,z}, yaw = 0, height = studs}},   at = bottom centre; height scales the model
--   spots = {Name = {x, y, z, yaw}}, seats = {Name = {x, top, back, yaw}}}
-- Every script in an inserted model is deleted (Toolbox models can carry malicious ones) and parts are anchored.
-- Town pieces for toolbox sets, at a real scale (a 5-stud person: door 7.5, window 3 x 4, floor 9).
-- building = {at = {x, z}, size = {w, h?, d}, floors = 2, yaw = 0 (front faces -Z at yaw 0), wall, roof, trim, door = {r,g,b},
--   door_x = 0, windows = true, chimney = true, awning = true}; the footprint is centred on `at`
local function col(t, default)
	t = t or default
	return Color3.fromRGB(t[1], t[2], t[3])
end

local function building(set, O, b)
	local w, d = (b.size and b.size[1]) or 14, (b.size and b.size[3]) or 10
	local floors, fh = b.floors or 2, 9
	local H = floors * fh
	local wall, roofc = col(b.wall, { 226, 214, 190 }), col(b.roof, { 150, 70, 60 })
	local trim, doorc = col(b.trim, { 245, 242, 235 }), col(b.door, { 120, 70, 50 })
	local dx = b.door_x or 0
	local base = CFrame.new(O + Vector3.new(b.at[1], 0, b.at[2])) * CFrame.Angles(0, math.rad(b.yaw or 0), 0)
	local function P(name, size, x, y, z, color, mat)
		return part(set, name, size, base * CFrame.new(x, y, z), color, mat)
	end
	if b.shop then
		-- shop front: flat roof with a cornice, big display window beside the door, striped awning, plain sign board, upper windows
		local H2 = floors * 8
		local sign = col(b.sign, { 60, 70, 90 })
		local stripe = col(b.awning_color, { 200, 60, 60 })
		P("Base", Vector3.new(w + 0.8, 0.8, d + 0.8), 0, 0.4, 0, rgb(150, 148, 144), Enum.Material.Concrete)
		P("Wall", Vector3.new(w, H2, d), 0, H2 / 2 + 0.4, 0, wall, Enum.Material[b.material or "Brick"])
		P("Cornice", Vector3.new(w + 1.0, 0.9, d + 1.0), 0, H2 + 0.85, 0, trim, Enum.Material.Concrete)
		P("Parapet", Vector3.new(w + 0.4, 1.4, d + 0.4), 0, H2 + 1.9, 0, wall, Enum.Material[b.material or "Brick"])
		P("Band", Vector3.new(w + 0.4, 0.4, d + 0.4), 0, 7.4, 0, trim)
		local fz2 = -d / 2
		local wx = if dx > 0 then -w / 4 else w / 4
		P("DoorFrame", Vector3.new(4.4, 7.2, 0.3), dx, 4.0, fz2 - 0.15, trim)
		P("Door", Vector3.new(3.5, 6.6, 0.4), dx, 3.7, fz2 - 0.25, doorc, Enum.Material.WoodPlanks)
		ball(part(set, "Knob", Vector3.new(0.4, 0.4, 0.4), base * CFrame.new(dx + 1.2, 3.8, fz2 - 0.6), rgb(220, 190, 90), Enum.Material.Metal))
		P("ShopFrame", Vector3.new(w * 0.42 + 0.6, 4.6, 0.3), wx, 3.5, fz2 - 0.15, trim)
		P("ShopWindow", Vector3.new(w * 0.42, 4, 0.4), wx, 3.5, fz2 - 0.25, rgb(168, 208, 232), Enum.Material.Glass)
		P("ShopSill", Vector3.new(w * 0.42 + 1, 0.5, 0.8), wx, 1.1, fz2 - 0.5, trim)
		local n = math.max(4, math.floor(w / 2))
		for i = 0, n - 1 do
			local x = -w / 2 + (i + 0.5) * w / n
			local c = if i % 2 == 0 then stripe else rgb(246, 242, 232)
			P("Awning", Vector3.new(w / n, 0.3, 3.6), x, 7.1, fz2 - 1.7, c, Enum.Material.Fabric).CFrame =
				base * CFrame.new(x, 7.1, fz2 - 1.7) * CFrame.Angles(math.rad(-14), 0, 0)
		end
		P("SignBoard", Vector3.new(w * 0.55, 1.6, 0.4), 0, 8.5, fz2 - 0.25, sign, Enum.Material.WoodPlanks)
		for f = 1, floors - 1 do
			local y = f * 8 + 4.8
			local m = math.max(2, math.floor(w / 5))
			for i = 0, m - 1 do
				local x = -w / 2 + (i + 0.5) * w / m
				P("WinFrame", Vector3.new(3.4, 4.2, 0.3), x, y, fz2 - 0.15, trim)
				P("Window", Vector3.new(2.8, 3.6, 0.4), x, y, fz2 - 0.25, rgb(168, 208, 232), Enum.Material.Glass)
				P("Sill", Vector3.new(3.8, 0.35, 0.7), x, y - 2.3, fz2 - 0.4, trim)
			end
		end
		return
	end
	P("Base", Vector3.new(w + 0.8, 0.8, d + 0.8), 0, 0.4, 0, rgb(150, 148, 144), Enum.Material.Concrete)
	P("Wall", Vector3.new(w, H, d), 0, H / 2 + 0.4, 0, wall, Enum.Material[b.material or "Plaster"])
	for f = 1, floors - 1 do
		P("Band", Vector3.new(w + 0.5, 0.45, d + 0.5), 0, f * fh + 0.4, 0, trim)
	end
	-- door
	local fz = -d / 2
	P("DoorFrame", Vector3.new(4.4, 8.2, 0.3), dx, 4.5, fz - 0.15, trim)
	P("Door", Vector3.new(3.5, 7.5, 0.4), dx, 4.15 + 0.4, fz - 0.25, doorc, Enum.Material.WoodPlanks)
	ball(part(set, "Knob", Vector3.new(0.4, 0.4, 0.4), base * CFrame.new(dx + 1.2, 4.4, fz - 0.6), rgb(220, 190, 90), Enum.Material.Metal))
	P("Step", Vector3.new(6, 0.5, 2.2), dx, 0.65, fz - 1.1, rgb(176, 172, 166), Enum.Material.Concrete)
	if b.awning ~= false then
		P("Awning", Vector3.new(6, 0.4, 2.6), dx, 9.0, fz - 1.3, roofc)
	end
	-- windows: front (skipping the door), and one on each side wall per floor
	if b.windows ~= false then
		local n = math.max(2, math.floor(w / 5))
		for f = 0, floors - 1 do
			local y = f * fh + 5.6
			for i = 0, n - 1 do
				local x = -w / 2 + (i + 0.5) * w / n
				if f > 0 or math.abs(x - dx) > 3.4 then
					P("WinFrame", Vector3.new(3.8, 4.8, 0.3), x, y, fz - 0.15, trim)
					P("Window", Vector3.new(3, 4, 0.4), x, y, fz - 0.25, rgb(168, 208, 232), Enum.Material.Glass)
					P("Sill", Vector3.new(4.2, 0.35, 0.7), x, y - 2.5, fz - 0.4, trim)
				end
			end
			for _, sx in { -1, 1 } do
				P("WinFrame", Vector3.new(0.3, 4.8, 3.8), sx * (w / 2 + 0.15), y, 0, trim)
				P("Window", Vector3.new(0.4, 4, 3), sx * (w / 2 + 0.25), y, 0, rgb(168, 208, 232), Enum.Material.Glass)
			end
		end
	end
	-- pitched roof, ridge along the width; stepped gable ends fill the sides
	local rise, half = d * 0.34, d / 2 + 1.1
	local len, ang = math.sqrt(half * half + rise * rise), math.atan2(rise, half)
	local top = H + 0.4
	for _, sz in { -1, 1 } do
		part(set, "Roof", Vector3.new(w + 1.6, 0.6, len), base * CFrame.new(0, top + rise / 2 + 0.1, sz * half / 2)
			* CFrame.Angles(sz * ang, 0, 0), roofc, Enum.Material.Slate)
	end
	for i = 1, 4 do
		P("Gable", Vector3.new(w, rise / 4, d * (1 - (i - 0.5) / 4.4)), 0, top + (i - 0.5) * rise / 4, 0, wall,
			Enum.Material[b.material or "Plaster"])
	end
	if b.chimney ~= false then
		P("Chimney", Vector3.new(2, rise + 3.5, 2), w / 3, top + (rise + 3.5) / 2 - 0.5, d / 5, rgb(150, 84, 70), Enum.Material.Brick)
		P("ChimneyCap", Vector3.new(2.6, 0.4, 2.6), w / 3, top + rise + 3.2, d / 5, rgb(110, 100, 96), Enum.Material.Concrete)
	end
end

-- road = {at = {x, z}, len, width = 14, dir = "x" | "z", sidewalk = 4}: asphalt, curbs, sidewalks, dashed centre line
local function road(set, O, r)
	local len, wd, sw = r.len or 100, r.width or 14, r.sidewalk or 4
	local base = CFrame.new(O + Vector3.new(r.at[1], 0, r.at[2])) * CFrame.Angles(0, if r.dir == "z" then math.pi / 2 else 0, 0)
	local function P(name, size, x, y, z, color, mat)
		return part(set, name, size, base * CFrame.new(x, y, z), color, mat)
	end
	P("Road", Vector3.new(len, 0.2, wd), 0, 0.1, 0, col(r.color, { 66, 68, 76 }), Enum.Material.Asphalt)
	for _, sz in { -1, 1 } do
		P("Curb", Vector3.new(len, 0.5, 0.7), 0, 0.25, sz * (wd / 2 + 0.35), rgb(190, 188, 182), Enum.Material.Concrete)
		P("Sidewalk", Vector3.new(len, 0.4, sw), 0, 0.2, sz * (wd / 2 + 0.7 + sw / 2), rgb(208, 204, 196), Enum.Material.Concrete)
	end
	if r.line ~= false then
		for x = -len / 2 + 4, len / 2 - 4, 8 do
			P("Line", Vector3.new(4, 0.08, 0.4), x, 0.22, 0, rgb(238, 226, 120))
		end
	end
end

---------------------------------------------------------------------------------------------- storybook town pieces
local WOOD, STONE = Enum.Material.Wood, Enum.Material.Cobblestone

-- low-poly pyramid from four corner wedges: base w x d, height h, standing at cf
local function pyramid(set, name, cf, w, h, d, color, mat)
	for i, q in { { 1, 1, 0 }, { -1, 1, 90 }, { -1, -1, 180 }, { 1, -1, 270 } } do
		local size = if i % 2 == 1 then Vector3.new(w / 2, h, d / 2) else Vector3.new(d / 2, h, w / 2)
		-- a CornerWedgePart rises to the corner at its (+X, -Z): turn each so the four peaks meet in the middle
		part(set, name, size, cf * CFrame.new(q[1] * w / 4, h / 2, q[2] * d / 4) * CFrame.Angles(0, math.rad(({ 90, 0, 270, 180 })[i]), 0),
			color, mat, "CornerWedgePart")
	end
end

local function ellipsoid(set, name, cf, size, color, mat)
	local p = part(set, name, size, cf, color, mat)
	local m = Instance.new("SpecialMesh")
	m.MeshType = Enum.MeshType.Sphere
	m.Parent = p
	return p
end

-- half-timbered house: stone ground floor, jettied plaster floors with dark beams, steep gabled roof, shutters,
-- flower boxes, a lantern by the door. b = building spec (docs/roblox-story-schema.md) + timber = true
local function timberHouse(set, O, b)
	local w, d = (b.size and b.size[1]) or 14, (b.size and b.size[3]) or 11
	local floors = b.floors or 2
	local wall, roofc, beam = col(b.wall, { 240, 226, 196 }), col(b.roof, { 168, 74, 52 }), col(b.trim, { 84, 54, 38 })
	local doorc, shut = col(b.door, { 120, 60, 44 }), col(b.shutter, { 62, 110, 96 })
	local dx = b.door_x or 0
	local base = CFrame.new(O + Vector3.new(b.at[1], 0, b.at[2])) * CFrame.Angles(0, math.rad(b.yaw or 0), 0)
	local function P(name, size, x, y, z, color, mat)
		return part(set, name, size, base * CFrame.new(x, y, z), color, mat)
	end
	local G = 9 -- ground floor height
	P("Plinth", Vector3.new(w + 0.8, 0.9, d + 0.8), 0, 0.45, 0, rgb(122, 116, 110), Enum.Material.Slate)
	P("Stone", Vector3.new(w, G, d), 0, G / 2, 0, col(b.stone, { 168, 160, 148 }), STONE)
	local fz = -d / 2
	P("DoorFrame", Vector3.new(4.8, 8, 0.5), dx, 4, fz - 0.2, beam, WOOD)
	P("Door", Vector3.new(3.7, 7.3, 0.5), dx, 3.75, fz - 0.35, doorc, Enum.Material.WoodPlanks)
	for _, y in { 1.8, 5.8 } do
		P("Hinge", Vector3.new(2.2, 0.35, 0.12), dx - 0.7, y, fz - 0.66, rgb(46, 46, 50), Enum.Material.Metal)
	end
	ball(P("Knob", Vector3.new(0.45, 0.45, 0.45), dx + 1.3, 3.7, fz - 0.75, rgb(222, 186, 84), Enum.Material.Metal))
	P("Step", Vector3.new(5.6, 0.6, 2), dx, 0.3, fz - 1.4, rgb(150, 144, 136), Enum.Material.Slate)
	P("LanternArm", Vector3.new(0.25, 0.25, 1.2), dx + 3, 7.2, fz - 0.6, rgb(46, 46, 50), Enum.Material.Metal)
	local g = P("LampGlow", Vector3.new(0.8, 1.1, 0.8), dx + 3, 6.4, fz - 1.1, rgb(255, 214, 130), Enum.Material.Neon)
	g:SetAttribute("Glow", rgb(255, 206, 120))
	local l = Instance.new("PointLight")
	l.Color, l.Range, l.Brightness = rgb(255, 196, 110), 16, 0.9
	l.Parent = g
	local function window(x, y, z, flowers_)
		P("WinFrame", Vector3.new(3.2, 4, 0.4), x, y, z - 0.15, beam, WOOD)
		local pane = P("Window", Vector3.new(2.6, 3.4, 0.4), x, y, z - 0.25, rgb(255, 226, 160), Enum.Material.Glass)
		pane.Reflectance = 0.05
		P("Mullion", Vector3.new(0.2, 3.4, 0.2), x, y, z - 0.45, beam, WOOD)
		P("Mullion", Vector3.new(2.6, 0.2, 0.2), x, y, z - 0.45, beam, WOOD)
		for _, sx in { -1, 1 } do
			P("Shutter", Vector3.new(1.3, 4, 0.3), x + sx * 2.35, y, z - 0.25, shut, Enum.Material.WoodPlanks)
		end
		if flowers_ then
			P("Box", Vector3.new(3.4, 0.8, 1), x, y - 2.4, z - 0.6, beam, WOOD)
			for i = -2, 2 do
				ball(P("Bloom", Vector3.new(0.8, 0.8, 0.8), x + i * 0.65, y - 1.8, z - 0.7 - 0.15 * (i % 2),
					if i % 2 == 0 then rgb(226, 70, 84) else rgb(250, 206, 92), Enum.Material.Grass))
			end
		end
	end
	for _, sx in { -1, 1 } do
		local x = sx * (w / 2 - 2.6)
		if math.abs(x - dx) > 4.6 then
			window(x, 4.9, fz, false)
		end
	end
	local top, W, D = G, w, d
	for f = 1, floors - 1 do -- upper floors stick out a little over the one below
		local fh = 7.6
		W, D = W + 1.2, D + 1.6
		local z0 = -D / 2
		P("Jetty", Vector3.new(W + 0.3, 0.7, D + 0.3), 0, top + 0.35, 0, beam, WOOD)
		P("Plaster", Vector3.new(W, fh, D), 0, top + 0.7 + fh / 2, 0, wall, Enum.Material.Plaster)
		local yc = top + 0.7 + fh / 2
		for _, sz in { -1, 1 } do
			local z = sz * (D / 2 + 0.06)
			for _, x in { -W / 2 + 0.35, -W / 6, W / 6, W / 2 - 0.35 } do
				P("Beam", Vector3.new(0.7, fh, 0.35), x, yc, z, beam, WOOD)
			end
			for _, sx in { -1, 1 } do -- diagonal braces in the outer bays
				part(set, "Brace", Vector3.new(0.55, fh * 1.04, 0.3), base * CFrame.new(sx * W / 3, yc, z) * CFrame.Angles(0, 0, sx * math.rad(27)), beam, WOOD)
			end
			P("Rail", Vector3.new(W, 0.6, 0.35), 0, top + 0.7 + fh - 0.3, z, beam, WOOD)
		end
		for _, sx in { -1, 1 } do
			for _, z in { -D / 2 + 0.4, 0, D / 2 - 0.4 } do
				P("Beam", Vector3.new(0.35, fh, 0.7), sx * (W / 2 + 0.06), yc, z, beam, WOOD)
			end
		end
		window(0, yc + 0.2, z0, f == 1)
		top += 0.7 + fh
	end
	-- steep roof, ridge front to back, so the street sees the pointed gable
	local rise, half = W * 0.62, W / 2 + 1.2
	local ang = math.atan2(rise * half / (W / 2), half)
	local len = half / math.cos(ang)
	local lift = rise * half / (W / 2)
	for _, sx in { -1, 1 } do
		part(set, "Roof", Vector3.new(len + 0.5, 0.8, D + 2.4), base * CFrame.new(sx * half / 2, top + rise - lift / 2 + 0.35, 0)
			* CFrame.Angles(0, 0, -sx * ang), roofc, Enum.Material.Slate)
		for _, sz in { -1, 1 } do -- gable ends: two wedges and their barge boards
			part(set, "Gable", Vector3.new(D - 0.2, rise, W / 2), base * CFrame.new(sx * W / 4, top + rise / 2, 0)
				* CFrame.Angles(0, sx * math.pi / 2 + math.pi, 0), wall, Enum.Material.Plaster, "WedgePart")
			part(set, "Barge", Vector3.new(len + 0.4, 0.9, 0.5), base * CFrame.new(sx * half / 2, top + rise - lift / 2, sz * (D / 2 + 1.1))
				* CFrame.Angles(0, 0, -sx * ang), beam, WOOD)
		end
	end
	P("Post", Vector3.new(0.6, rise * 0.8, 0.3), 0, top + rise * 0.4, -D / 2 - 0.05, beam, WOOD)
	if b.chimney ~= false then
		P("Chimney", Vector3.new(2.2, rise + 2, 2.2), W / 4, top + rise * 0.5 + 1.6, D / 4, rgb(150, 92, 74), Enum.Material.Brick)
		P("ChimneyCap", Vector3.new(2.8, 0.5, 2.8), W / 4, top + rise + 2.7, D / 4, rgb(104, 96, 90), Enum.Material.Slate)
	end
	if b.sign_color then -- a hanging shop sign (a plain coloured shape, no text)
		P("SignArm", Vector3.new(0.3, 0.3, 3.2), dx - 3.4, 8.4, fz - 1.6, rgb(46, 46, 50), Enum.Material.Metal)
		P("Sign", Vector3.new(0.3, 2.4, 2.4), dx - 3.4, 6.9, fz - 2.1, beam, Enum.Material.WoodPlanks)
		ellipsoid(set, "SignLoaf", base * CFrame.new(dx - 3.4, 6.9, fz - 2.1), Vector3.new(0.7, 1.1, 1.8), col(b.sign_color), Enum.Material.Sand)
	end
end

local STORY = {}

-- crenellated stone wall along x: len, h (height), gate = width of an arched opening in the middle
function STORY.wall(P, q)
	local len, h, th = q.len or 60, q.h or 22, 5
	local c, dark = col(q.color, { 158, 154, 148 }), rgb(120, 116, 112)
	local gate = q.gate or 0
	local function run(x0, x1)
		P("Wall", Vector3.new(x1 - x0, h, th), (x0 + x1) / 2, h / 2, 0, c, STONE)
		P("WallBase", Vector3.new(x1 - x0, 2.4, th + 1.2), (x0 + x1) / 2, 1.2, 0, dark, Enum.Material.Slate)
	end
	if gate > 0 then
		run(-len / 2, -gate / 2)
		run(gate / 2, len / 2)
		local gh = gate * 1.25
		P("Lintel", Vector3.new(gate, h - gh, th), 0, (h + gh) / 2, 0, c, STONE)
		for _, sx in { -1, 1 } do
			P("GatePost", Vector3.new(2.4, gh + 2, th + 1.4), sx * (gate / 2 + 0.6), (gh + 2) / 2, 0, dark, Enum.Material.Slate)
		end
		P("GateBeam", Vector3.new(gate + 3.6, 1.8, th + 1.5), 0, gh + 0.9, 0, dark, Enum.Material.Slate)
	else
		run(-len / 2, len / 2)
	end
	P("Walk", Vector3.new(len, 1, th + 1.6), 0, h + 0.5, 0, dark, Enum.Material.Slate)
	for x = -len / 2 + 1.6, len / 2 - 1.6, 5 do
		P("Merlon", Vector3.new(3, 3, 1.4), x, h + 2.5, -th / 2, c, STONE)
		P("Merlon", Vector3.new(3, 3, 1.4), x, h + 2.5, th / 2, c, STONE)
	end
end

-- square tower with a pyramid roof, slit windows and a banner
function STORY.tower(P, q, set, base)
	local h, w = q.h or 36, q.w or 12
	local c = col(q.color, { 166, 160, 152 })
	P("Tower", Vector3.new(w, h, w), 0, h / 2, 0, c, STONE)
	P("TowerBase", Vector3.new(w + 1.6, 3, w + 1.6), 0, 1.5, 0, rgb(118, 114, 110), Enum.Material.Slate)
	P("TowerTop", Vector3.new(w + 2.4, 3, w + 2.4), 0, h + 1.5, 0, rgb(126, 122, 118), Enum.Material.Slate)
	for _, f in { 0.4, 0.72 } do
		P("Slit", Vector3.new(1.4, 4.4, 0.3), 0, h * f, -w / 2 - 0.1, rgb(255, 206, 120), Enum.Material.Neon)
	end
	pyramid(set, "TowerRoof", base * CFrame.new(0, h + 3, 0), w + 4, w * 1.1, w + 4, col(q.roof, { 70, 96, 132 }), Enum.Material.Slate)
	P("Banner", Vector3.new(4, 11, 0.2), 0, h - 8, -w / 2 - 0.5, col(q.banner, { 196, 60, 54 }), Enum.Material.Fabric)
end

function STORY.fountain(P, q)
	local c = rgb(190, 184, 174)
	local function drum(name, r, hgt, y, color, mat)
		local p = P(name, Vector3.new(hgt, r * 2, r * 2), 0, y, 0, color, mat)
		p.Shape = Enum.PartType.Cylinder
		p.CFrame *= CFrame.Angles(0, 0, math.pi / 2)
	end
	drum("Basin", 6, 2, 1, c, Enum.Material.Slate)
	drum("Water", 5.2, 0.3, 2, rgb(96, 190, 226), Enum.Material.Glass)
	drum("Column", 1.1, 5, 3.5, c, Enum.Material.Slate)
	drum("Bowl", 2.8, 0.8, 6, c, Enum.Material.Slate)
	drum("BowlWater", 2.3, 0.2, 6.45, rgb(96, 190, 226), Enum.Material.Glass)
end

-- a grassy hill that could be something else: overlapping mounds, boulders, a few pines. w = width, h = height
function STORY.hill(P, q, set, base)
	local w, h = q.w or 50, q.h or 26
	local g1, g2 = col(q.color, { 98, 160, 74 }), rgb(84, 142, 66)
	ellipsoid(set, "Mound", base * CFrame.new(0, 0, 0), Vector3.new(w, h * 2, w * 0.8), g1, Enum.Material.Grass)
	ellipsoid(set, "Mound", base * CFrame.new(-w * 0.3, 0, -w * 0.08), Vector3.new(w * 0.55, h * 1.3, w * 0.55), g2, Enum.Material.Grass)
	ellipsoid(set, "Mound", base * CFrame.new(w * 0.31, 0, -w * 0.05), Vector3.new(w * 0.5, h * 1.45, w * 0.55), g2, Enum.Material.Grass)
	local r = Random.new(7)
	for i = 1, 9 do
		local s = r:NextNumber(0.05, 0.12) * w
		local x = r:NextNumber(-0.36, 0.36) * w
		local y = h * math.sqrt(math.max(0, 1 - (x / (w * 0.5)) ^ 2)) * 0.8
		part(set, "Boulder", Vector3.new(s, s * 0.8, s), base * CFrame.new(x, y * r:NextNumber(0.5, 0.95), -w * 0.4 * math.sqrt(math.max(0, 1 - (y / h) ^ 2)) - 0.5)
			* CFrame.Angles(i, i * 2, i * 0.7), rgb(128, 128, 126), Enum.Material.Slate)
	end
end

function STORY.pine(P, q, set, base)
	local s = q.s or 1
	P("Trunk", Vector3.new(1.2, 4, 1.2) * s, 0, 2 * s, 0, rgb(96, 66, 44), WOOD)
	for i = 0, 3 do
		pyramid(set, "Needles", base * CFrame.new(0, (2.6 + i * 2.7) * s, 0) * CFrame.Angles(0, i * 0.6, 0), (8 - i * 1.6) * s, 5 * s, (8 - i * 1.6) * s,
			col(q.color, { 52, 110, 74 }):Lerp(rgb(130, 180, 110), i * 0.1), Enum.Material.Grass)
	end
end

-- mountain range piece: a few low-poly peaks with snow caps. w = width, h = height of the tallest
function STORY.mountain(P, q, set, base)
	local w, h = q.w or 90, q.h or 60
	local c = col(q.color, { 120, 130, 156 })
	for i, m in { { 0, 0, 1 }, { -0.42, 0.1, 0.66 }, { 0.4, 0.06, 0.76 }, { 0.12, -0.16, 0.5 } } do
		local mw, mh = w * (0.45 + 0.35 * m[3]), h * m[3]
		local cf = base * CFrame.new(m[1] * w, 0, m[2] * w) * CFrame.Angles(0, i * 0.7, 0)
		pyramid(set, "Peak", cf, mw, mh, mw * 0.9, c:Lerp(rgb(90, 96, 124), (i % 3) * 0.2), Enum.Material.Slate)
		if q.snow ~= false then
			pyramid(set, "Snow", cf * CFrame.new(0, mh * 0.62 + 0.3, 0), mw * 0.4, mh * 0.395, mw * 0.36, rgb(240, 246, 255), Enum.Material.Snow)
		end
	end
end

function STORY.deadtree(P, q, set, base)
	local s, c = q.s or 1, col(q.color, { 66, 56, 58 })
	local function limb(cf, len, th, depth, r)
		part(set, "Limb", Vector3.new(th, len, th), cf * CFrame.new(0, len / 2, 0), c, WOOD)
		if depth > 0 then
			for i = 1, 3 do
				limb(cf * CFrame.new(0, len * (0.55 + 0.15 * i), 0) * CFrame.Angles(0, i * 2.1 + r, 0) * CFrame.Angles(math.rad(28 + i * 8), 0, 0),
					len * 0.6, th * 0.6, depth - 1, r + i)
			end
		end
	end
	limb(base * CFrame.Angles(0.06, 0, 0.08), 7 * s, 1.4 * s, 2, (q.yaw or 0))
end

function STORY.rocks(P, q, set, base)
	local r, s = Random.new((q.seed or 1) * 13), q.s or 1
	for i = 1, q.count or 6 do
		local k = r:NextNumber(0.8, 3) * s
		part(set, "Rock", Vector3.new(k * 1.2, k, k), base * CFrame.new(r:NextNumber(-5, 5) * s, k * 0.25, r:NextNumber(-3, 3) * s)
			* CFrame.Angles(r:NextNumber(0, 3), r:NextNumber(0, 3), r:NextNumber(0, 3)), col(q.color, { 118, 114, 112 }), Enum.Material.Slate)
	end
end

-- striped market stall with crates of produce
function STORY.stall(P, q, set, base)
	local c = col(q.color, { 206, 70, 60 })
	for _, sx in { -3.6, 3.6 } do
		for _, sz in { -1.8, 1.8 } do
			P("Pole", Vector3.new(0.4, 8, 0.4), sx, 4, sz, rgb(120, 84, 56), WOOD)
		end
	end
	P("Counter", Vector3.new(8, 3, 3.4), 0, 1.5, 0, rgb(146, 102, 66), Enum.Material.WoodPlanks)
	for i = 0, 5 do
		part(set, "Canopy", Vector3.new(1.5, 0.3, 5.6), base * CFrame.new(-3.75 + i * 1.5, 8.2, 0) * CFrame.Angles(math.rad(-12), 0, 0),
			if i % 2 == 0 then c else rgb(248, 240, 224), Enum.Material.Fabric)
	end
	local r = Random.new(q.seed or 3)
	for i = -3, 3 do
		for j = 0, 1 do
			ball(P("Goods", Vector3.new(1, 1, 1), i * 1.05, 3.4, -0.9 + j * 1.1, ({ rgb(226, 72, 60), rgb(246, 188, 70), rgb(122, 176, 72) })[r:NextInteger(1, 3)]))
		end
	end
end

function STORY.barrel(P, q)
	local p = P("Barrel", Vector3.new(3.4, 2.6, 2.6), 0, 1.7, 0, rgb(142, 94, 58), Enum.Material.WoodPlanks)
	p.Shape = Enum.PartType.Cylinder
	p.CFrame *= CFrame.Angles(0, 0, math.pi / 2)
	for _, y in { 0.8, 2.6 } do
		local h = P("Hoop", Vector3.new(0.3, 2.75, 2.75), 0, y, 0, rgb(70, 70, 76), Enum.Material.Metal)
		h.Shape = Enum.PartType.Cylinder
		h.CFrame *= CFrame.Angles(0, 0, math.pi / 2)
	end
end

-- shelf of loaves; w = width
function STORY.breadshelf(P, q, set, base)
	local w = q.w or 8
	P("ShelfBack", Vector3.new(w, 9, 0.4), 0, 4.5, 0.8, rgb(116, 78, 52), Enum.Material.WoodPlanks)
	for y = 1, 7, 2 do
		P("Shelf", Vector3.new(w, 0.3, 2), 0, y, 0, rgb(146, 102, 66), WOOD)
		for i = 0, math.floor(w / 1.7) - 1 do
			ellipsoid(set, "Loaf", base * CFrame.new(-w / 2 + 0.95 + i * 1.7, y + 0.6, -0.1), Vector3.new(1.5, 1, 1.3),
				if (i + y) % 3 == 0 then rgb(176, 110, 56) else rgb(218, 158, 88), Enum.Material.Sand)
		end
	end
end

-- brick oven with a dark arched mouth (add a "fire" vfx in front of OvenMouth)
function STORY.oven(P, q)
	P("Oven", Vector3.new(9, 9, 5), 0, 4.5, 0, rgb(176, 106, 84), Enum.Material.Brick)
	P("Hood", Vector3.new(6, 8, 4), 0, 13, 0.4, rgb(164, 98, 78), Enum.Material.Brick)
	P("OvenMouth", Vector3.new(5, 4, 0.4), 0, 4.4, -2.45, rgb(34, 22, 20), Enum.Material.Slate)
	P("OvenLip", Vector3.new(6.4, 0.7, 1.6), 0, 2.1, -3, rgb(120, 112, 106), Enum.Material.Slate)
end

-- small things set on counters or in arms: loaf, roll, bundle (a baby in a blanket)
function STORY.roll(P, q, set, base)
	local y = q.y or 0
	ellipsoid(set, "Roll", base * CFrame.new(0, y + 0.35, 0), Vector3.new(1.1, 0.75, 0.9), rgb(226, 164, 88), Enum.Material.Sand)
	ellipsoid(set, "RollTop", base * CFrame.new(0, y + 0.5, 0), Vector3.new(0.9, 0.55, 0.7), rgb(196, 124, 58), Enum.Material.Sand)
end

function STORY.bundle(P, q, set, base)
	local y = q.y or 0
	local at = base * CFrame.new(0, y, 0) * CFrame.Angles(0, 0, math.rad(14))
	ellipsoid(set, "Blanket", at, Vector3.new(2.2, 1.15, 1.15), rgb(244, 226, 170), Enum.Material.Fabric)
	ellipsoid(set, "Fold", at * CFrame.new(0.35, 0.1, 0), Vector3.new(1.2, 1.3, 1.25), rgb(250, 236, 196), Enum.Material.Fabric)
	ball(part(set, "BabyHead", Vector3.new(0.85, 0.85, 0.85), at * CFrame.new(0.95, 0.12, -0.22), col(q.skin, { 160, 105, 75 })))
	ellipsoid(set, "BabyHair", at * CFrame.new(1.05, 0.34, -0.12), Vector3.new(0.75, 0.6, 0.8), rgb(40, 28, 26), Enum.Material.Fabric)
	for _, z in { -0.16, 0.16 } do
		part(set, "BabyEye", Vector3.new(0.18, 0.05, 0.06), at * CFrame.new(0.92, 0.1 + z * 1.1, -0.64) * CFrame.Angles(0, 0, math.pi / 2), rgb(30, 24, 24))
	end
end

-- prop = {kind = "tree" | "lamp" | "fence" | "hedge" | "bench", at = {x, z}, yaw, len, s}
local function prop(set, O, q)
	local x, z = q.at[1], q.at[2]
	local home = set
	if q.name then -- a named prop is one model a shot can hide or move ("scenery": {"SM_Set/<set>/<name>": ...})
		set = Instance.new("Model")
		set.Name = q.name
		set.Parent = home
	end
	local base = CFrame.new(O + Vector3.new(x, 0, z)) * CFrame.Angles(0, math.rad(q.yaw or 0), 0)
	local function P(name, size, lx, ly, lz, color, mat)
		return part(set, name, size, base * CFrame.new(lx, ly, lz), color, mat)
	end
	if STORY[q.kind] then
		STORY[q.kind](P, q, set, base)
	elseif q.kind == "tree" then
		tree(set, O, x, z, q.s or 1)
	elseif q.kind == "lamp" then
		P("LampPole", Vector3.new(0.5, 12, 0.5), 0, 6, 0, rgb(46, 48, 54), Enum.Material.Metal)
		P("LampArm", Vector3.new(0.4, 0.4, 2.4), 0, 12, -1.1, rgb(46, 48, 54), Enum.Material.Metal)
		local g = P("LampHead", Vector3.new(1.4, 0.7, 1.8), 0, 11.8, -2.2, rgb(255, 238, 190), Enum.Material.Neon)
		g.Name = "LampGlow"
		g:SetAttribute("Glow", rgb(255, 214, 140))
		local l = Instance.new("PointLight")
		l.Color, l.Range, l.Brightness = rgb(255, 214, 140), 30, 1.2
		l.Parent = g
	elseif q.kind == "fence" then
		local n = q.len or 10
		P("FenceRail", Vector3.new(n, 0.4, 0.3), 0, 2.2, 0, rgb(244, 240, 232), Enum.Material.Wood)
		P("FenceRail", Vector3.new(n, 0.4, 0.3), 0, 1.0, 0, rgb(244, 240, 232), Enum.Material.Wood)
		for i = 0, math.floor(n / 1.6) do
			P("FencePost", Vector3.new(0.5, 3, 0.4), -n / 2 + i * 1.6, 1.5, 0, rgb(244, 240, 232), Enum.Material.Wood)
		end
	elseif q.kind == "hedge" then
		P("Hedge", Vector3.new(q.len or 8, 3, 2), 0, 1.5, 0, rgb(70, 138, 64), Enum.Material.Grass)
	elseif q.kind == "car" then
		local c = col(q.color, { 180, 50, 50 })
		P("CarBody", Vector3.new(11, 1.8, 4.8), 0, 1.9, 0, c, Enum.Material.SmoothPlastic)
		P("CarCabin", Vector3.new(5.6, 1.7, 4.3), -0.4, 3.6, 0, c, Enum.Material.SmoothPlastic)
		P("CarGlass", Vector3.new(5.8, 1.2, 4.4), -0.4, 3.65, 0, rgb(70, 90, 110), Enum.Material.Glass)
		P("CarBumper", Vector3.new(11.4, 0.5, 5), 0, 1.2, 0, rgb(60, 60, 66), Enum.Material.Metal)
		for _, sx in { -3.5, 3.5 } do
			for _, sz in { -2.4, 2.4 } do
				local w = P("CarWheel", Vector3.new(0.9, 2.2, 2.2), sx, 1.1, sz, rgb(28, 28, 32), Enum.Material.SmoothPlastic)
				w.Shape = Enum.PartType.Cylinder
				w.CFrame = base * CFrame.new(sx, 1.1, sz) * CFrame.Angles(0, math.pi / 2, 0)
			end
		end
	elseif q.kind == "planter" then
		P("PlanterBox", Vector3.new(3.4, 1.4, 3.4), 0, 0.7, 0, rgb(150, 144, 136), Enum.Material.Concrete)
		ball(P("PlanterBush", Vector3.new(3, 2.6, 3), 0, 2.3, 0, rgb(64, 130, 62), Enum.Material.Grass))
	elseif q.kind == "crosswalk" then
		for i = -4, 4 do
			P("Crosswalk", Vector3.new(0.9, 0.08, q.len or 7), i * 1.8, 0.24, 0, rgb(244, 242, 236), Enum.Material.SmoothPlastic)
		end
	elseif q.kind == "bench" then
		P("BenchSeat", Vector3.new(5, 0.4, 1.6), 0, 1.7, 0, rgb(140, 96, 62), Enum.Material.WoodPlanks)
		P("BenchBack", Vector3.new(5, 1.6, 0.3), 0, 2.8, 0.7, rgb(140, 96, 62), Enum.Material.WoodPlanks)
		for _, sx in { -2.1, 2.1 } do
			P("BenchLeg", Vector3.new(0.4, 1.6, 1.4), sx, 0.8, 0, rgb(52, 52, 58), Enum.Material.Metal)
		end
	else
		error("unknown prop kind: " .. tostring(q.kind))
	end
end

function Build.toolbox(spec, name: string, x: number)
	local root = workspace:FindFirstChild("SM_Set")
	if not root then
		root = Instance.new("Folder")
		root.Name = "SM_Set"
		root.Parent = workspace
	end
	local old = root:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	local set = Instance.new("Model")
	set.Name = name
	local O = Vector3.new(x, 0, 0)
	local function v(t)
		return Vector3.new(t[1], t[2], t[3])
	end
	for _, g in spec.ground or {} do
		local p = part(set, g.name or "Ground", v(g.size), CFrame.new(O + v(g.at)), rgb(g.color[1], g.color[2], g.color[3]),
			Enum.Material[g.material or "SmoothPlastic"])
		p.Transparency = g.transparency or 0
		if g.yaw or g.tilt then
			p.CFrame *= CFrame.Angles(0, math.rad(g.yaw or 0), 0) * CFrame.Angles(math.rad(g.tilt or 0), 0, 0)
		end
	end
	for _, r in spec.roads or {} do
		road(set, O, r)
	end
	for _, b in spec.buildings or {} do
		(if b.timber then timberHouse else building)(set, O, b)
	end
	for _, q in spec.props or {} do
		prop(set, O, q)
	end
	for i, m in spec.models or {} do
		local holder = Instance.new("Model")
		holder.Name = "Asset" .. i .. "_" .. tostring(m.id)
		for _, o in game:GetObjects("rbxassetid://" .. tostring(m.id)) do
			o.Parent = holder
		end
		for _, d in holder:GetDescendants() do
			if d:IsA("LuaSourceContainer") or d:IsA("Sound") or d:IsA("Camera") then
				d:Destroy()
			elseif d:IsA("SpawnLocation") then
				d:Destroy()
			elseif d:IsA("BasePart") then
				d.Anchored = true
			end
		end
		assert(holder:FindFirstChildWhichIsA("BasePart", true), "toolbox model has no parts: " .. tostring(m.id))
		if m.fit then -- scale to fit inside a width x height x depth box (world axes, after the yaw)
			local cf, size = holder:GetBoundingBox()
			local R = CFrame.Angles(0, math.rad(m.yaw or 0), 0) * cf.Rotation
			local function span(axis: string): number
				return math.abs(R.RightVector[axis]) * size.X + math.abs(R.UpVector[axis]) * size.Y
					+ math.abs(R.LookVector[axis]) * size.Z
			end
			holder:ScaleTo(holder:GetScale() * math.min(m.fit[1] / span("X"), m.fit[2] / span("Y"), m.fit[3] / span("Z")))
		elseif m.height then
			local size = select(2, holder:GetBoundingBox())
			holder:ScaleTo(m.height / size.Y)
		end
		holder:PivotTo(CFrame.Angles(0, math.rad(m.yaw or 0), 0) * holder:GetPivot().Rotation + holder:GetPivot().Position)
		local cf = holder:GetBoundingBox()
		local size = select(2, holder:GetBoundingBox())
		local R = cf.Rotation
		local tall = math.abs(R.RightVector.Y) * size.X + math.abs(R.UpVector.Y) * size.Y + math.abs(R.LookVector.Y) * size.Z
		holder:PivotTo(holder:GetPivot() + (O + v(m.at) + Vector3.new(0, tall / 2, 0) - cf.Position))
		holder.Parent = set
	end
	local spots = {}
	for n, s in spec.spots or {} do
		spot(set, O, n, s[1], s[2], s[3], s[4])
		table.insert(spots, n)
	end
	for n, s in spec.seats or {} do
		seat(set, O, n, s[1], s[2], s[3], s[4])
		table.insert(spots, n)
	end
	set.Parent = root
	table.sort(spots)
	return table.concat(spots, ",")
end

local function findPath(path: string)
	local node = workspace
	for seg in string.gmatch(path, "[^/]+") do
		node = node and node:FindFirstChild(seg)
	end
	return node
end

-- spec = {hair = "id", shirt = id, pants = id, skin = {r,g,b}, flat = {r,g,b} (solid figure), scale = 1, start = "SM_Set/x/Spot" or {x,y,z,yaw}}
-- play the R15 sit clip in Edit (Animator stepped by hand) and measure the hips in the root's frame
local function measureSit(m: Model): (number, number)
	local hum = m:FindFirstChildOfClass("Humanoid")
	local an = hum:FindFirstChildOfClass("Animator")
	local a = Instance.new("Animation")
	a.AnimationId = "rbxassetid://2506281703"
	local tr = an:LoadAnimation(a)
	local t0 = os.clock()
	while tr.Length == 0 and os.clock() - t0 < 10 do
		task.wait()
	end
	tr:Play(0)
	an:StepAnimations(0.5)
	local root = m:FindFirstChild("HumanoidRootPart") :: BasePart
	local minY, maxZ = math.huge, -math.huge
	for _, n in { "LowerTorso", "LeftUpperLeg", "RightUpperLeg" } do
		local p = m:FindFirstChild(n) :: BasePart
		local h = p.Size / 2
		for _, sx in { -1, 1 } do
			for _, sy in { -1, 1 } do
				for _, sz in { -1, 1 } do
					local c = root.CFrame:PointToObjectSpace(p.CFrame:PointToWorldSpace(Vector3.new(sx * h.X, sy * h.Y, sz * h.Z)))
					minY, maxZ = math.min(minY, c.Y), math.max(maxZ, c.Z)
				end
			end
		end
	end
	tr:Stop(0)
	an:StepAnimations(0.1)
	tr:Destroy()
	assert(minY < 0 and minY > -4, "sit measure failed: " .. minY)
	return -minY, maxZ
end

function Build.avatar(name: string, spec)
	local old = workspace:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	local d = Instance.new("HumanoidDescription")
	local skin = if spec.skin then Color3.fromRGB(spec.skin[1], spec.skin[2], spec.skin[3]) else rgb(234, 184, 146)
	for _, k in { "HeadColor", "TorsoColor", "LeftArmColor", "RightArmColor", "LeftLegColor", "RightLegColor" } do
		d[k] = skin
	end
	d.HairAccessory = tostring(spec.hair or "")
	d.Shirt = tonumber(spec.shirt) or 0
	d.Pants = tonumber(spec.pants) or 0
	local r6 = spec.rig == "R6"
	-- layered (3D) clothing, R15 only: {{id, type = "TShirt" | "Shirt" | "Sweater" | "Jacket" | "Pants" | "Shorts" |
	-- "DressSkirt" | "LeftShoe" | "RightShoe"}}; it wraps over the body (and the classic shirt/pants under it)
	if spec.layered and not r6 then
		local ORDER = { LeftShoe = 1, RightShoe = 1, Pants = 2, Shorts = 2, TShirt = 3, Shirt = 4, DressSkirt = 5,
			Sweater = 6, Jacket = 7 }
		local list = {}
		for _, it in spec.layered do
			table.insert(list, { AssetId = tonumber(it.id), AccessoryType = Enum.AccessoryType[it.type], IsLayered = true,
				Order = ORDER[it.type] or 5 })
		end
		d:SetAccessories(list, false) -- false: keep the hair (rigid accessories)
	end
	local m = game:GetService("Players"):CreateHumanoidModelFromDescription(d,
		if r6 then Enum.HumanoidRigType.R6 else Enum.HumanoidRigType.R15)
	m.Name = name
	local a = m:FindFirstChild("Animate") -- the shot runtime plays the clips itself
	if a then
		a:Destroy()
	end
	local hum = m:FindFirstChildOfClass("Humanoid")
	if not hum:FindFirstChildOfClass("Animator") then
		Instance.new("Animator").Parent = hum
	end
	hum.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None -- no name tag over heads
	-- root height above the soles at scale 1 (R6 = 3); the runtime stands characters on spots with it
	local rootH = 3
	if not r6 then
		local low = math.huge
		for _, n in { "LeftFoot", "RightFoot" } do
			local f = m:FindFirstChild(n)
			low = math.min(low, f.Position.Y - f.Size.Y / 2)
		end
		rootH = m.HumanoidRootPart.Position.Y - low
	end
	m:SetAttribute("SM_RootH", rootH)
	if not r6 then
		-- R15's default head is a dynamic-head mesh whose UVs don't fit classic face art: weld a classic head (the R6
		-- head mesh) over it for our face decals, and hide the original (hair stays on its attachments)
		local head = m:FindFirstChild("Head") :: BasePart
		local fh = Instance.new("Part")
		fh.Name = "SM_FaceHead"
		fh.Size = Vector3.new(2, 1, 1)
		fh.CanCollide, fh.CanQuery, fh.CanTouch, fh.Massless = false, false, false, true
		fh.Color = head.Color
		fh.TopSurface, fh.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
		local sm = Instance.new("SpecialMesh")
		sm.MeshType = Enum.MeshType.Head
		sm.Scale = Vector3.new(1.25, 1.25, 1.25)
		sm.Parent = fh
		fh.CFrame = head.CFrame
		local w = Instance.new("WeldConstraint")
		w.Part0, w.Part1 = head, fh
		w.Parent = fh
		local face = Instance.new("Decal")
		face.Name = "face"
		face.Texture = "rbxasset://textures/face.png"
		face.Parent = fh
		fh.Parent = m
		head.Transparency = 1
		for _, c in head:GetChildren() do
			if c:IsA("Decal") then
				c:Destroy()
			end
		end
		-- hair/hats are fitted to the dynamic head, which is taller than the classic head welded over it: they floated
		-- ~0.2 studs above the face. Lower the head's hat/hair attachments (scale 1 here; ScaleTo scales them).
		for _, n in { "HairAttachment", "HatAttachment" } do
			local at = head:FindFirstChild(n)
			if at then
				at.Position -= Vector3.new(0, 0.18, 0)
			end
		end
	end
	-- spec.flat = {r,g,b}: a solid single-colour figure (shadows): no clothes, no hair, no textures, all parts one colour
	if spec.flat then
		local col = Color3.fromRGB(spec.flat[1], spec.flat[2], spec.flat[3])
		for _, c in m:GetChildren() do
			if c:IsA("Accessory") or c:IsA("Shirt") or c:IsA("Pants") or c:IsA("ShirtGraphic") then
				c:Destroy()
			end
		end
		for _, p in m:GetDescendants() do
			if p:IsA("SurfaceAppearance") or p:IsA("Decal") and p.Name ~= "face" then
				p:Destroy()
			elseif p:IsA("BasePart") and p.Name ~= "HumanoidRootPart" then
				p.Color, p.Material = col, Enum.Material.SmoothPlastic
			end
		end
	end
	for _, p in m:GetDescendants() do
		if p:IsA("BasePart") then
			p.Anchored = false
		end
	end
	local root = m:FindFirstChild("HumanoidRootPart")
	root.Anchored = true
	m.Parent = workspace
	-- sitting: root height above the bottom of the thighs, and root -> back of the hips (scale 1, before ScaleTo), measured from
	-- Roblox's sit clip (R6: from its fixed sit pose)
	local sitH, sitBack = 1, 0.5
	if not r6 then
		sitH, sitBack = measureSit(m)
	end
	m:SetAttribute("SM_SitH", sitH)
	m:SetAttribute("SM_SitBack", sitBack)
	if spec.scale and spec.scale ~= 1 then
		m:ScaleTo(spec.scale)
	end
	local sc = m:GetScale()
	local feet, yaw = Vector3.zero, 0
	if type(spec.start) == "string" then
		local p = findPath(spec.start)
		assert(p, "start spot not found: " .. spec.start)
		feet = p.Position + Vector3.new(0, p.Size.Y / 2, 0)
		local l = p.CFrame.LookVector
		yaw = math.deg(math.atan2(-l.X, -l.Z))
	elseif type(spec.start) == "table" then
		feet = Vector3.new(spec.start[1], spec.start[2], spec.start[3])
		yaw = spec.start[4] or 0
	end
	local want = CFrame.new(feet + Vector3.new(0, rootH * sc, 0)) * CFrame.Angles(0, math.rad(yaw), 0)
	m:PivotTo(want * root.CFrame:Inverse() * m:GetPivot())
	local acc = 0
	for _, c in m:GetChildren() do
		if c:IsA("Accessory") then
			acc += 1
		end
	end
	return string.format("%s: %s, accessories %d, scale %.2f", name, if r6 then "R6" else "R15", acc, sc)
end

return Build
