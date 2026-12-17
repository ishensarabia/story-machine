--!nonstrict
-- Shot visual effects on the playtest CLIENT (ReplicatedStorage.SM_Vfx; used by shot.luau, schema in
-- docs/roblox-story-schema.md "Visual effects").
--   Vfx.begin(list, resolve)        build the parts of a shot's effects (resolve(point) -> Vector3, follows characters)
--   Vfx.step(t, seconds, clock)     place everything for shot time t (0..1); clock = the shot's own time in seconds
--   Vfx.clear()                     remove them
-- Everything is a function of t (no physics, no emitters), so a still shows exactly what the video shows at that
-- moment and slow-motion recording needs no special care. Shapes are faceted low-poly meshes made here.

local AssetService = game:GetService("AssetService")

local Vfx = {}
local live = {} -- {step = function(u, t, seconds, clock), during}
local folder: Folder? = nil
local meshes = {}

------------------------------------------------------------------------------------------------------------- shapes
local function editable(verts, tris): MeshPart
	local em = AssetService:CreateEditableMesh()
	local id = {}
	for i, p in verts do
		id[i] = em:AddVertex(p)
	end
	for _, t in tris do
		em:AddTriangle(id[t[1]], id[t[2]], id[t[3]])
	end
	local fixed = AssetService:CreateEditableMeshAsync(Content.fromObject(em), { FixedSize = true })
	em:Destroy()
	local mp = AssetService:CreateMeshPartAsync(Content.fromObject(fixed))
	mp.Anchored, mp.CanCollide, mp.CanQuery, mp.CastShadow = true, false, false, false
	return mp
end

-- a crystal / flame tongue along +Y: widest at `waist`, `n` sides, flat facets (no shared vertices)
local function shardMesh(n: number, waist: number): MeshPart
	local v, t = {}, {}
	local function tri(a, b, c)
		local k = #v
		v[k + 1], v[k + 2], v[k + 3] = a, b, c
		table.insert(t, { k + 1, k + 2, k + 3 })
	end
	local top, low = Vector3.new(0, 0.5, 0), Vector3.new(0, -0.5, 0)
	for i = 0, n - 1 do
		local a0, a1 = i / n * math.pi * 2, (i + 1) / n * math.pi * 2
		local p0 = Vector3.new(math.cos(a0) * 0.5, waist, math.sin(a0) * 0.5)
		local p1 = Vector3.new(math.cos(a1) * 0.5, waist, math.sin(a1) * 0.5)
		tri(p0, top, p1)
		tri(p1, low, p0)
	end
	return editable(v, t)
end

-- flat ring (outer diameter 1) with a bevelled cross-section
local function ringMesh(n: number, inner: number): MeshPart
	local v, t = {}, {}
	for i = 0, n - 1 do
		local a = i / n * math.pi * 2
		local c, s = math.cos(a), math.sin(a)
		table.insert(v, Vector3.new(c * 0.5, -0.5, s * 0.5))
		table.insert(v, Vector3.new(c * (inner + 0.5) / 2, 0.5, s * (inner + 0.5) / 2))
		table.insert(v, Vector3.new(c * inner, -0.5, s * inner))
	end
	for i = 0, n - 1 do
		local a, b = i * 3, ((i + 1) % n) * 3
		for _, q in { { 1, 2 }, { 2, 3 }, { 3, 1 } } do
			table.insert(t, { a + q[1], a + q[2], b + q[1] })
			table.insert(t, { b + q[1], a + q[2], b + q[2] })
		end
	end
	return editable(v, t)
end

local function shape(kind: string): BasePart
	if kind == "ball" or kind == "block" then
		local p = Instance.new("Part")
		p.Anchored, p.CanCollide, p.CanQuery, p.CastShadow = true, false, false, false
		p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
		if kind == "ball" then
			p.Shape = Enum.PartType.Ball
		end
		return p
	end
	if not meshes[kind] then
		meshes[kind] = if kind == "ring" then ringMesh(40, 0.4) elseif kind == "flame" then shardMesh(5, -0.18) else shardMesh(6, -0.28)
	end
	return meshes[kind]:Clone()
end

------------------------------------------------------------------------------------------------------------ helpers
local function rgb(c, default): Color3
	c = c or default
	return Color3.fromRGB(c[1], c[2], c[3])
end

local function new(kind: string, color: Color3, mat: Enum.Material?): BasePart
	local p = shape(kind)
	p.Color, p.Material = color, mat or Enum.Material.Neon
	p.Transparency = 1
	p.Parent = folder
	return p
end

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local function outCubic(x: number): number
	return 1 - (1 - math.clamp(x, 0, 1)) ^ 3
end

-- upright part whose +Y points along `dir`
local function along(at: Vector3, dir: Vector3, spin: number?): CFrame
	local d = if dir.Magnitude > 1e-4 then dir.Unit else Vector3.yAxis
	local side = if math.abs(d.Y) > 0.98 then Vector3.xAxis else Vector3.yAxis
	local x = side:Cross(d).Unit
	return CFrame.fromMatrix(at, x, d, x:Cross(d)) * CFrame.Angles(0, spin or 0, 0)
end

local DIM = 0.3 -- every effect light: at full strength they burn pale ground and faces out to white
local function light(parent: BasePart, color: Color3, range: number, brightness: number): PointLight
	local l = Instance.new("PointLight")
	l.Color, l.Range, l.Brightness, l.Shadows = color, math.min(range, 60), brightness * DIM, false
	l.Parent = parent
	return l
end

-------------------------------------------------------------------------------------------------------------- kinds
local K = {}

-- glowing memories floating from one point to another: a bright core in a soft shell with a tail of motes
function K.memory(f, at, rnd)
	local color = rgb(f.color, { 255, 206, 92 })
	local n, size, arc = f.count or 1, f.size or 0.9, f.arc or 3
	local orbs = {}
	for i = 1, n do
		local o = { core = new("ball", color:Lerp(Color3.new(1, 1, 1), 0.55)), shell = new("ball", color, Enum.Material.ForceField),
			halo = new("ball", color), tail = {}, side = (rnd:NextNumber() - 0.5) * 2 * math.min(n - 1, 4) * 0.7,
			up = rnd:NextNumber(0.7, 1.3), delay = if n > 1 then (i - 1) / n * 0.6 else 0 }
		light(o.core, color, 12 * size, 2)
		for j = 1, 9 do
			o.tail[j] = new(if j % 3 == 0 then "shard" else "ball", color)
		end
		table.insert(orbs, o)
	end
	return function(u, _, _, clock)
		local a, b = at(f.from), at(f.to)
		local flat = Vector3.new(b.X - a.X, 0, b.Z - a.Z)
		local right = if flat.Magnitude > 0.1 then flat.Unit:Cross(Vector3.yAxis) else Vector3.xAxis
		for i, o in orbs do
			local w = (u - o.delay) / (1 - (if n > 1 then 0.6 else 0))
			local function path(x: number): Vector3
				local e = smooth(x)
				return a:Lerp(b, e) + Vector3.new(0, math.sin(e * math.pi) * arc * o.up, 0)
					+ right * (math.sin(e * math.pi) * o.side + math.sin(clock * 2 + i) * 0.12)
			end
			local on = w > 0 and w < 1
			local s = size * smooth(w * 8) * smooth((1 - w) * 10)
			local p = path(w)
			o.core.Transparency, o.shell.Transparency, o.halo.Transparency = if on then 0 else 1, if on then 0 else 1, if on then 0.78 else 1
			o.core.Size, o.core.CFrame = Vector3.one * math.max(s * 0.62, 0.05), CFrame.new(p)
			o.shell.Size, o.shell.CFrame = Vector3.one * math.max(s * 1.15, 0.05), CFrame.new(p) * CFrame.Angles(clock, clock * 1.3, 0)
			o.halo.Size, o.halo.CFrame = Vector3.one * math.max(s * 1.5, 0.05), CFrame.new(p)
			for j, m in o.tail do
				local back = w - j * 0.022
				local show = on and back > 0
				m.Transparency = if show then 0.15 + j * 0.08 else 1
				local ms = math.max(s * 0.32 * (1 - j / 11), 0.05)
				m.Size = if j % 3 == 0 then Vector3.new(ms * 0.7, ms * 1.6, ms * 0.7) else Vector3.one * ms
				m.CFrame = CFrame.new(path(math.max(back, 0)) + Vector3.new(math.sin(clock * 5 + j * 2) * 0.05 * j,
					math.cos(clock * 4 + j) * 0.05 * j, 0)) * CFrame.Angles(clock * 2, j, clock)
			end
		end
	end
end

-- a torrent of faceted flame / crystal tongues from a mouth to a target; hottest (lightest) in the middle
function K.breath(f, at, rnd)
	local outer, mid, hot = rgb(f.color, { 255, 92, 24 }), rgb(f.color2, { 255, 176, 40 }), rgb(f.color3, { 255, 246, 190 })
	local width, n = f.width or 5, f.count or 70
	local tongues = {}
	for _ = 1, n do
		local r = rnd:NextNumber()
		local p = new("flame", if r > 0.62 then outer elseif r > 0.28 then mid else hot)
		table.insert(tongues, { p = p, r = r, ang = rnd:NextNumber(0, 6.283), phase = rnd:NextNumber(), len = rnd:NextNumber(0.7, 1.5),
			spin = rnd:NextNumber(-2, 2) })
	end
	local core = new("ball", hot)
	core.Size = Vector3.one * 0.1
	local glow = light(core, outer, 46, 5)
	return function(u, _, _, clock)
		local a, b = at(f.from), at(f.to)
		local d = b - a
		local reach = outCubic(u * 4) -- the front rushes out, then the stream holds and dies from the mouth
		local dying = smooth((u - 0.8) / 0.2)
		local x = (if math.abs(d.Unit.Y) > 0.98 then Vector3.xAxis else Vector3.yAxis):Cross(d.Unit).Unit
		local y = d.Unit:Cross(x)
		for _, q in tongues do
			local s = (q.phase + clock * 1.9) % 1
			local show = u > 0 and u < 1 and s < reach and s > dying * 0.98
			q.p.Transparency = if show then 0.02 + 0.25 * s * s else 1
			if show then
				local spread = (0.12 + s * 0.88) * width * q.r * 0.62
				local ang = q.ang + clock * q.spin
				local out = x * math.cos(ang) + y * math.sin(ang)
				local fat = (0.3 + s * 1.1) * width * 0.32 * (1.15 - q.r * 0.5)
				q.p.Size = Vector3.new(fat, fat * 2.3 * q.len, fat)
				q.p.CFrame = along(a + d * s + out * spread, d.Unit + out * 0.3 * s + Vector3.new(0, 0.12 * s, 0), clock * 3 + q.ang)
			end
		end
		core.CFrame = CFrame.new(a:Lerp(b, 0.6 * reach))
		glow.Enabled = u > 0 and u < 1
		glow.Brightness = (4 + math.sin(clock * 31) * 1.2) * DIM
	end
end

-- rings racing out over the ground (and a soft dome flash)
function K.shockwave(f, at)
	local color, radius = rgb(f.color, { 190, 236, 255 }), f.radius or 14
	local rings = {}
	for i = 1, f.rings or 3 do
		rings[i] = new("ring", color:Lerp(Color3.new(1, 1, 1), math.max(0, 0.25 * (3 - i))))
	end
	local dome = new("ball", color, Enum.Material.ForceField)
	local glow = light(dome, color, radius * 3, 0)
	return function(u)
		local c = at(f.at)
		for i, r in rings do
			local w = math.clamp(u * 1.35 - (i - 1) * 0.14, 0, 1)
			local rad = math.max(radius * outCubic(w), 0.1)
			r.Transparency = if w <= 0 or w >= 1 then 1 else 0.1 + 0.9 * w ^ 2
			r.Size = Vector3.new(rad * 2, math.max(0.06 * radius * (1 - w), 0.05), rad * 2)
			r.CFrame = CFrame.new(c + Vector3.new(0, 0.2 + i * 0.12, 0))
		end
		dome.Transparency = if u <= 0 or u >= 0.6 then 1 else 0
		dome.Size = Vector3.one * math.max(radius * 1.5 * outCubic(u * 1.6), 0.1)
		dome.CFrame = CFrame.new(c)
		glow.Brightness = if u > 0 and u < 1 then 7 * DIM * (1 - u) ^ 2 else 0
	end
end

-- chunks thrown up from the ground with puffs of dust
function K.debris(f, at, rnd)
	local color, radius, high = rgb(f.color, { 122, 116, 108 }), f.radius or 6, f.height or 7
	local bits, puffs = {}, {}
	for _ = 1, f.count or 26 do
		local k = rnd:NextNumber(0.8, 1.0)
		local p = new(if rnd:NextNumber() > 0.45 then "block" else "shard", Color3.new(color.R * k, color.G * k, color.B * k), Enum.Material.Slate)
		p.CastShadow = true
		table.insert(bits, { p = p, a = rnd:NextNumber(0, 6.283), r = rnd:NextNumber(0.35, 1.1), h = rnd:NextNumber(0.45, 1.2),
			s = rnd:NextNumber(0.35, 1) ^ 2 * (f.size or 1.6), w = rnd:NextNumber(-9, 9) })
	end
	for _ = 1, 16 do
		table.insert(puffs, { p = new("ball", color:Lerp(Color3.new(1, 1, 1), 0.45), Enum.Material.SmoothPlastic), a = rnd:NextNumber(0, 6.283),
			r = rnd:NextNumber(0.4, 1.2), s = rnd:NextNumber(0.25, 0.6) * radius * 0.55 })
	end
	return function(u)
		local c = at(f.at)
		for _, b in bits do
			local x = math.clamp(u * 1.25, 0, 1)
			local y = 4 * b.h * high * x * (1 - x)
			b.p.Transparency = if u <= 0 or u >= 1 then 1 else 0
			b.p.Size = Vector3.new(b.s, b.s * 0.8, b.s * 0.9)
			b.p.CFrame = CFrame.new(c + Vector3.new(math.cos(b.a) * b.r * radius * x, y + b.s * 0.3, math.sin(b.a) * b.r * radius * x))
				* CFrame.Angles(b.w * x, b.w * 0.7 * x, 0)
		end
		for _, q in puffs do
			local e = outCubic(u * 1.3)
			q.p.Transparency = if u <= 0 or u >= 1 then 1 else 0.35 + 0.65 * smooth(u)
			q.p.Size = Vector3.one * math.max(q.s * (0.3 + e), 0.05)
			q.p.CFrame = CFrame.new(c + Vector3.new(math.cos(q.a) * q.r * radius * e, q.s * (0.3 + 0.5 * u), math.sin(q.a) * q.r * radius * e))
		end
	end
end

-- crystals bursting out of the ground: around `at`, or in a line from `at` to `to`. They stay for the rest of the shot.
function K.crystals(f, at, rnd)
	local color, high = rgb(f.color, { 158, 74, 255 }), f.height or 4
	local n, radius = f.count or 18, f.radius or 4
	local all = {}
	for i = 1, n do
		local bright = rnd:NextNumber()
		local p = new("shard", color:Lerp(if bright > 0.6 then Color3.new(1, 1, 1) else Color3.new(0.2, 0, 0.35), bright * 0.35),
			if bright > 0.72 then Enum.Material.Neon else Enum.Material.Glass)
		p.CastShadow = true
		table.insert(all, { p = p, k = (i - 1) / n, a = rnd:NextNumber(0, 6.283), r = rnd:NextNumber() ^ 0.6, h = rnd:NextNumber(0.4, 1) * high,
			lean = rnd:NextNumber(0.1, 0.55), spin = rnd:NextNumber(0, 3) })
	end
	local lamp = new("ball", color)
	lamp.Size = Vector3.one * 0.1
	local glow = light(lamp, color, 26, 3)
	return function(u)
		local a = at(f.at)
		local b = if f.to then at(f.to) else a
		for _, q in all do
			local w = math.clamp((u - q.k * 0.6) / 0.22, 0, 1)
			local g = if w >= 1 then 1 else outCubic(w) * (1 + 0.25 * math.sin(w * math.pi))
			q.p.Transparency = if w <= 0 then 1 else 0.04
			local out = Vector3.new(math.cos(q.a), 0, math.sin(q.a))
			local base = (if f.to then a:Lerp(b, q.k) else a) + out * q.r * radius
			local hh = math.max(q.h * g, 0.05)
			q.p.Size = Vector3.new(q.h * 0.34, hh, q.h * 0.34)
			q.p.CFrame = along(base + Vector3.new(0, hh * 0.22, 0), Vector3.yAxis + out * q.lean, q.spin)
		end
		lamp.CFrame = CFrame.new(a:Lerp(b, 0.5) + Vector3.new(0, 2, 0))
		glow.Enabled = u > 0.05
	end
end

-- glowing cracks running out over flat ground; they stay for the rest of the shot
function K.cracks(f, at, rnd)
	local color, radius = rgb(f.color, { 96, 206, 255 }), f.radius or 10
	local segs = {}
	local arms, steps = f.count or 9, 6
	for i = 1, arms do
		local ang, p = i / arms * 6.283 + rnd:NextNumber(-0.3, 0.3), Vector3.zero
		for j = 1, steps do
			ang += rnd:NextNumber(-0.55, 0.55)
			local q = p + Vector3.new(math.cos(ang), 0, math.sin(ang)) * radius / steps * rnd:NextNumber(0.7, 1.2)
			table.insert(segs, { p = new("block", color), a = p, b = q, k = (j - 1) / steps, w = (1 - (j - 1) / steps) * radius * 0.035 })
			p = q
		end
	end
	return function(u)
		local c = at(f.at) + Vector3.new(0, 0.06, 0)
		for _, s in segs do
			local w = math.clamp((u * 1.8 - s.k) * 6, 0, 1)
			s.p.Transparency = if w <= 0 then 1 else 0
			local e = s.a:Lerp(s.b, math.max(w, 0.02))
			s.p.Size = Vector3.new(math.max(s.w, 0.06), 0.08, (e - s.a).Magnitude + s.w * 0.5)
			s.p.CFrame = CFrame.lookAt(c + (s.a + e) / 2, c + e)
		end
	end
end

-- energy round a character: shards and motes spiralling up, a ring at the feet, a coloured light
function K.aura(f, at, rnd)
	local color, size, n = rgb(f.color, { 255, 206, 92 }), f.size or 3, f.count or 26
	local bits = {}
	for i = 1, n do
		table.insert(bits, { p = new(if i % 3 == 0 then "shard" else "ball", color:Lerp(Color3.new(1, 1, 1), rnd:NextNumber(0, 0.6))),
			tall = if i % 3 == 0 then 3 else 1,
			a = rnd:NextNumber(0, 6.283), ph = rnd:NextNumber(), r = rnd:NextNumber(0.6, 1.15), s = rnd:NextNumber(0.5, 1) })
	end
	local ring = new("ring", color)
	local lamp = new("ball", color)
	lamp.Size = Vector3.one * 0.1
	local glow = light(lamp, color, size * 6, 3)
	return function(u, _, _, clock)
		local c = at(f.at)
		local k = smooth(u * 6) * (if f.stay then 1 else smooth((1 - u) * 6))
		for _, b in bits do
			local s = (b.ph + clock * 0.55) % 1
			local ang = b.a + clock * 2.2 + s * 3
			b.p.Transparency = if k < 0.02 then 1 else 0.1 + 0.9 * s ^ 2
			local w = math.max(size * 0.085 * b.s * k * (1.2 - s), 0.05)
			b.p.Size = Vector3.new(w, w * b.tall, w)
			b.p.CFrame = CFrame.new(c + Vector3.new(math.cos(ang) * size * b.r, (s * 2.4 - 0.9) * size, math.sin(ang) * size * b.r))
		end
		ring.Transparency = if k < 0.02 then 1 else 0.35
		local w = size * (2.3 + 0.2 * math.sin(clock * 5))
		ring.Size = Vector3.new(w, 0.12, w)
		ring.CFrame = CFrame.new(c - Vector3.new(0, size * 0.9, 0)) * CFrame.Angles(0, clock, 0)
		lamp.CFrame = CFrame.new(c)
		glow.Brightness = 3 * DIM * k
	end
end

-- jagged bolts between two points, redrawn 14 times a second
function K.lightning(f, at)
	local color, n, bolts = rgb(f.color, { 150, 210, 255 }), 9, f.count or 2
	local segs = {}
	for i = 1, bolts * n do
		segs[i] = new("block", if i % 4 == 0 then Color3.new(1, 1, 1) else color)
	end
	local lamp = new("ball", color)
	lamp.Size = Vector3.one * 0.1
	local glow = light(lamp, color, 40, 6)
	return function(u, _, _, clock)
		local a, b = at(f.from), at(f.to)
		local tick_ = math.floor(clock * 14)
		local on = u > 0 and u < 1 and (tick_ % 5 ~= 4)
		local r = Random.new(tick_ * 7 + 1)
		local wide = (b - a).Magnitude * 0.09
		for j = 0, bolts - 1 do
			local p = a
			for i = 1, n do
				local q = a:Lerp(b, i / n)
				if i < n then
					q += Vector3.new(r:NextNumber(-1, 1), r:NextNumber(-1, 1), r:NextNumber(-1, 1)) * wide
				end
				local s = segs[j * n + i]
				s.Transparency = if on then 0 else 1
				local th = (f.size or 0.35) * (if j == 0 then 1 else 0.5)
				s.Size = Vector3.new(th, th, (q - p).Magnitude + th * 0.6)
				s.CFrame = CFrame.lookAt((p + q) / 2, q + Vector3.new(1e-3, 0, 0))
				p = q
			end
		end
		lamp.CFrame = CFrame.new(a:Lerp(b, 0.7))
		glow.Enabled = on
	end
end

-- motes drifting through the air of a place: ash, embers, fireflies, snow (fall = true)
function K.motes(f, at, rnd)
	local color, radius, high = rgb(f.color, { 255, 170, 70 }), f.radius or 14, f.height or 10
	local flake = f.shape == "flake"
	local all = {}
	for _ = 1, f.count or 60 do
		table.insert(all, { p = new(if flake then "block" else "ball", color, if f.dull then Enum.Material.SmoothPlastic else nil),
			x = rnd:NextNumber(-1, 1), z = rnd:NextNumber(-1, 1), ph = rnd:NextNumber(), s = rnd:NextNumber(0.4, 1) * (f.size or 0.16),
			v = rnd:NextNumber(0.6, 1.4) })
	end
	return function(_, _, _, clock)
		local c = at(f.at)
		for i, m in all do
			local s = (m.ph + clock * 0.07 * m.v * (f.speed or 1)) % 1
			local y = if f.fall then 1 - s else s
			m.p.Transparency = math.clamp(0.1 + math.abs(s - 0.5) ^ 3 * 7, 0, 1)
			m.p.Size = Vector3.new(m.s, if flake then math.max(m.s * 0.2, 0.05) else m.s, m.s)
			m.p.CFrame = CFrame.new(c + Vector3.new(m.x * radius + math.sin(clock * 0.8 + i) * 0.8, y * high, m.z * radius + math.cos(clock * 0.6 + i) * 0.8))
				* CFrame.Angles(clock + i, clock * 0.7, i)
		end
	end
end

-- a standing fire of faceted tongues (on a creature's back, a brazier, burning ground)
function K.fire(f, at, rnd)
	local outer, mid, hot = rgb(f.color, { 255, 84, 20 }), rgb(f.color2, { 255, 168, 36 }), rgb(f.color3, { 255, 240, 170 })
	local size = f.size or 2
	local all = {}
	for _ = 1, f.count or 16 do
		local r = rnd:NextNumber()
		table.insert(all, { p = new("flame", if r > 0.6 then outer elseif r > 0.25 then mid else hot), r = r, a = rnd:NextNumber(0, 6.283),
			ph = rnd:NextNumber(), v = rnd:NextNumber(1.1, 1.9) })
	end
	local lamp = new("ball", mid)
	lamp.Size = Vector3.one * 0.1
	local glow = light(lamp, mid, size * 9, 2.5)
	return function(u, _, _, clock)
		local c = at(f.at)
		local k = if f.stay == false then smooth(u * 8) * smooth((1 - u) * 6) else 1
		for _, q in all do
			local s = (q.ph + clock * q.v * 0.8) % 1
			local fat = math.max(size * 0.55 * (1 - s) * (1.2 - q.r * 0.5) * k, 0.05)
			local wide = size * 0.5 * q.r * (1 - 0.5 * s)
			q.p.Transparency = if k < 0.02 then 1 else 0.05 + 0.5 * s ^ 3
			q.p.Size = Vector3.new(fat, fat * 2.2, fat)
			q.p.CFrame = along(c + Vector3.new(math.cos(q.a) * wide, s * size * 1.5, math.sin(q.a) * wide),
				Vector3.new(math.sin(clock * 6 + q.a) * 0.15, 1, math.cos(clock * 5 + q.a) * 0.15), q.a + clock)
		end
		lamp.CFrame = CFrame.new(c + Vector3.new(0, size * 0.6, 0))
		glow.Brightness = (2.2 + math.sin(clock * 17 + c.X) * 0.5) * DIM * k
	end
end

-- a coloured light, optionally with a visible glowing ball (a core, a spell's spill); stay = false fades it out
function K.light(f, at)
	local lamp = new("ball", rgb(f.color, { 120, 210, 255 }))
	lamp.Size = Vector3.one * math.max(f.size or 0.1, 0.05)
	local glow = light(lamp, lamp.Color, f.range or 30, f.brightness or 4)
	return function(u, _, _, clock)
		lamp.CFrame = CFrame.new(at(f.at))
		local k = if f.stay == false then smooth(u * 5) * smooth((1 - u) * 5) else 1
		if f.flicker and math.noise(clock * 7, 3.3) < -0.05 then
			k *= 0.15
		end
		lamp.Transparency = if (f.size or 0) > 0.1 then 1 - k else 1
		glow.Brightness = (f.brightness or 4) * DIM * k
	end
end

--------------------------------------------------------------------------------------------------------------- shot
function Vfx.clear()
	table.clear(live)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

function Vfx.begin(list, resolve)
	Vfx.clear()
	if not list or #list == 0 then
		return
	end
	folder = Instance.new("Folder")
	folder.Name = "SM_Fx"
	folder.Parent = workspace
	for i, f in list do
		assert(K[f.kind], "unknown vfx kind " .. tostring(f.kind))
		local step = K[f.kind](f, resolve, Random.new((f.seed or 0) + i * 131))
		table.insert(live, { step = step, during = f.during or { 0, 1 } })
	end
end

function Vfx.step(t: number, seconds: number, clock: number)
	for _, e in live do
		local a, b = e.during[1], e.during[2]
		e.step(math.clamp((t - a) / math.max(b - a, 1e-3), 0, 1), t, seconds, clock)
	end
end

return Vfx
