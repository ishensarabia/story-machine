--!nonstrict
-- asset-forge models on the playtest CLIENT (ReplicatedStorage.SM_Models; data from sm/roblox_models.py).
--   Models.load()                        build every instance listed in ReplicatedStorage.SM_Assets (once)
--   Models.pose(model, clip, time)       a rigged creature at `time` seconds of a clip (asset-forge anims JSON)
--   Models.length(model, clip)           clip length in seconds, loops (boolean)
-- Meshes are EditableMeshes (nothing uploaded, colour map only). The mesh origin lands at the MeshPart's centre.
-- Creatures get Motor6Ds (R15 joint names for bipeds, bone names otherwise) posed by writing C0 directly, so a
-- still can freeze any moment of a clip.

local HttpService = game:GetService("HttpService")
local AssetService = game:GetService("AssetService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Models = {}
local rigs = {} -- model -> {joints = {part = {m, rest}}, clips = {name = anim}}

local JOINT = { LowerTorso = "Root", UpperTorso = "Waist", Head = "Neck" }
for _, s in { "Left", "Right" } do
	JOINT[s .. "UpperArm"], JOINT[s .. "LowerArm"], JOINT[s .. "Hand"] = s .. "Shoulder", s .. "Elbow", s .. "Wrist"
	JOINT[s .. "UpperLeg"], JOINT[s .. "LowerLeg"], JOINT[s .. "Foot"] = s .. "Hip", s .. "Knee", s .. "Ankle"
end

local function read(asset: Instance, kind: string)
	local folder = asset:FindFirstChild(kind)
	if not folder then
		return nil
	end
	local chunks = {}
	for i = 1, #folder:GetChildren() do
		chunks[i] = (folder:WaitForChild(tostring(i)) :: StringValue).Value
	end
	return HttpService:JSONDecode(table.concat(chunks))
end

local function meshPart(d, name: string, tex: string): MeshPart
	local em = AssetService:CreateEditableMesh()
	local v, u = table.create(#d.v), table.create(#d.uv)
	for i, p in d.v do
		v[i] = em:AddVertex(Vector3.new(p[1], p[2], p[3]))
	end
	for i, q in d.uv do
		u[i] = em:AddUV(Vector2.new(q[1], q[2]))
	end
	for _, t in d.t do
		local f = em:AddTriangle(v[t[1] + 1], v[t[2] + 1], v[t[3] + 1])
		em:SetFaceUVs(f, { u[t[1] + 1], u[t[2] + 1], u[t[3] + 1] })
	end
	-- a growable EditableMesh reserves memory for a full-size one (the client's budget runs out after a few):
	-- keep a fixed-size copy instead
	local fixed = AssetService:CreateEditableMeshAsync(Content.fromObject(em), { FixedSize = true })
	em:Destroy()
	assert(fixed, "out of EditableMesh memory at part " .. name)
	local mp = AssetService:CreateMeshPartAsync(Content.fromObject(fixed))
	mp.Name, mp.TextureID = name, tex
	mp.CanCollide, mp.Massless = false, true
	return mp
end

-- where an instance stands: on top of a spot part (facing its front) or at [x, y, z(, yaw)]
local function place(at): CFrame
	if type(at) == "string" then
		local node: Instance = workspace
		for part in string.gmatch(at, "[^/]+") do
			node = assert(node:FindFirstChild(part), "spot not found: " .. at)
		end
		local p = node :: BasePart
		local look = p.CFrame.LookVector
		local yaw = math.atan2(-look.X, -look.Z)
		return CFrame.new(p.Position + Vector3.new(0, p.Size.Y / 2, 0)) * CFrame.Angles(0, yaw, 0)
	end
	return CFrame.new(at[1], at[2], at[3]) * CFrame.Angles(0, math.rad(at[4] or 0), 0)
end

local function prop(spec, asset: Instance): Model
	local model = Instance.new("Model")
	local mp = meshPart(read(asset, "mesh"), "Mesh", spec.tex)
	mp.Anchored = true
	mp.Parent = model
	model.PrimaryPart = mp
	model:SetAttribute("SM_Height", mp.Size.Y)
	return model
end

local function creature(spec, asset: Instance): Model
	local d = read(asset, "rig")
	local model = Instance.new("Model")
	local parts, root = {}, nil
	for _, b in d.bones do
		local mp = meshPart(b, b.name, (b.tex and spec.texs and spec.texs[b.tex]) or spec.tex)
		mp.Anchored = false
		mp.CFrame = CFrame.new(b.center[1], b.center[2], b.center[3])
		mp.Parent = model
		parts[b.name] = mp
		if not b.parent then
			root = b
		end
	end
	-- the HumanoidRootPart sits over the middle of the footprint at the root joint's height, so turning and
	-- standing on a spot work like they do for avatars
	local hrp = Instance.new("Part")
	hrp.Name, hrp.Size, hrp.Transparency = "HumanoidRootPart", Vector3.new(4, 4, 2), 1
	hrp.Anchored, hrp.CanCollide = true, false
	hrp.CFrame = CFrame.new(0, root.joint[2], 0)
	hrp.Parent = model
	model.PrimaryPart = hrp
	local rig = { joints = {}, clips = {} }
	local function joint(part: string, name: string, p0: BasePart, p1: BasePart, at: CFrame)
		local m = Instance.new("Motor6D")
		m.Name, m.Part0, m.Part1 = name, p0, p1
		m.C0, m.C1 = p0.CFrame:Inverse() * at, p1.CFrame:Inverse() * at
		m.Parent = p1
		rig.joints[part] = { m = m, rest = m.C0 }
	end
	local function at(b): CFrame
		return CFrame.new(b.joint[1], b.joint[2], b.joint[3])
	end
	joint(root.name, JOINT[root.name] or "Root", hrp, parts[root.name], at(root))
	for _, b in d.bones do
		if b.parent and parts[b.parent] then
			joint(b.name, JOINT[b.name] or b.name, parts[b.parent], parts[b.name], at(b))
		end
	end
	local anims = read(asset, "anims")
	for _, a in if anims then anims.anims else {} do
		rig.clips[a.name] = a
	end
	model:SetAttribute("SM_RootH", root.joint[2])
	model:SetAttribute("SM_Creature", true)
	rigs[model] = rig
	return model
end

function Models.load()
	local data = ReplicatedStorage:FindFirstChild("SM_Assets")
	if not data then
		return "no models"
	end
	local made = {}
	for _, spec in HttpService:JSONDecode(data:GetAttribute("Instances")) do
		local old = workspace:FindFirstChild(spec.studio)
		if old then
			old:Destroy() -- (client only) e.g. an older copy saved in the place
		end
		local asset = data:WaitForChild(spec.asset)
		local model = if asset:FindFirstChild("rig") then creature(spec, asset) else prop(spec, asset)
		model.Name = spec.studio
		local at = place(spec.at) * CFrame.Angles(0, math.rad(spec.turn or 0), 0)
		if model:GetAttribute("SM_Creature") then
			model:PivotTo(at * CFrame.new(0, model:GetAttribute("SM_RootH"), 0))
		else
			model:PivotTo(at)
		end
		model.Parent = workspace
		if spec.scale and spec.scale ~= 1 then
			model:ScaleTo(spec.scale)
		end
		table.insert(made, spec.studio)
		task.wait()
	end
	return table.concat(made, ", ")
end

local function sample(a, t: number)
	local keys = a.keys
	local length = keys[#keys].t
	t = if a.loop then t % length else math.clamp(t, 0, length)
	local i = 1
	while i < #keys - 1 and keys[i + 1].t <= t do
		i += 1
	end
	local k0, k1 = keys[i], keys[i + 1] or keys[i]
	local u = if k1.t > k0.t then math.clamp((t - k0.t) / (k1.t - k0.t), 0, 1) else 0
	if k0.ease ~= "Linear" then -- cubic in-out, like the KeyframeSequences asset-forge makes
		u = if u < 0.5 then 4 * u ^ 3 else 1 - (-2 * u + 2) ^ 3 / 2
	end
	return k0.poses, k1.poses, u
end

local function cf(v, scale: number): CFrame
	if not v then
		return CFrame.identity
	end
	return CFrame.new(v[1] * scale, v[2] * scale, v[3] * scale)
		* CFrame.fromEulerAnglesXYZ(math.rad(v[4]), math.rad(v[5]), math.rad(v[6]))
end

function Models.length(model: Model, name: string): (number, boolean)
	local a = rigs[model] and rigs[model].clips[name]
	if not a then
		return 0, true
	end
	return a.keys[#a.keys].t, a.loop == true
end

function Models.pose(model: Model, name: string, t: number)
	local rig = rigs[model]
	local a = rig and rig.clips[name]
	if not a then
		return
	end
	local p0, p1, u = sample(a, t)
	local scale = model:GetScale()
	for part, j in rig.joints do
		local move = cf(p0[part], scale):Lerp(cf(p1[part], scale), u)
		j.m.C0 = CFrame.new(j.rest.Position * scale) * j.rest.Rotation * move
	end
end

return Models
