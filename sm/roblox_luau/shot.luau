--!strict
-- story-machine shot runtime (client side of the Roblox backend). Lives in ReplicatedStorage.SM_Shot; sm/roblox_render.py
-- pushes it, starts a playtest and calls it on the CLIENT once per shot:
--   Shot.setup()                       hide CoreGui, take the camera
--   Shot.still(plan, 0.5)              pose the shot at t (0..1 of the move) for a still
--   Shot.run(plan, seconds)            MAGENTA flash, camera move, GREEN flash (the recording is cut at the markers)
-- plan = {faces = {Model = expr}, poses = {Model = pose}, turns = {Model = deg}, hidden = {Model = bool},
--         lights = {path = bool}, light_cues = {{at, lights}}, camera = {...}} (built by roblox_render.shot_plan).
-- Camera: target (model / instance path) + angle/dist/height around the target's facing, or explicit from/look points;
-- fov (vertical, default 50) / fov_end zooms the lens over the move.
-- move = push_in | pull_out | pan_left | pan_right | tilt_up | tilt_down | orbit | rise | drop | static.

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local StarterGui = game:GetService("StarterGui")
local Faces = require(script.Parent:WaitForChild("SM_Faces"))

local Shot = {}

-- R6 rest C0s; a pose rotates each joint about its C0 Z axis (right side +deg = forward/up, left side -deg)
local REST = {
	["Right Shoulder"] = CFrame.new(1, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0),
	["Left Shoulder"] = CFrame.new(-1, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0),
	["Right Hip"] = CFrame.new(1, -1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0),
	["Left Hip"] = CFrame.new(-1, -1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0),
}
local POSES: { [string]: { [string]: number } } = {
	stand = {},
	sit = { ["Right Hip"] = 90, ["Left Hip"] = -90, ["Right Shoulder"] = 25, ["Left Shoulder"] = -25 },
	point = { ["Right Shoulder"] = 100 },
	arms_out = { ["Right Shoulder"] = 90, ["Left Shoulder"] = -90 },
	scared = { ["Right Shoulder"] = 140, ["Left Shoulder"] = -140 },
	wave = { ["Right Shoulder"] = 160 },
}
Shot.POSES = POSES

local camCF = CFrame.new()
local camFov = 50
local animators: { RBXScriptConnection } = {}

function Shot.setup()
	pcall(function()
		StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.All, false)
	end)
	local cam = workspace.CurrentCamera
	RunService:BindToRenderStep("SM_Camera", Enum.RenderPriority.Last.Value + 1, function()
		cam.CameraType = Enum.CameraType.Scriptable -- the default camera module keeps resetting it
		cam.FieldOfView = camFov
		cam.CFrame = camCF
	end)
	return tostring(cam.ViewportSize)
end

local function find(path: string): Instance?
	local node: Instance? = workspace
	for part in string.gmatch(path, "[^/]+") do
		node = node and node:FindFirstChild(part)
	end
	return node
end

local function pose(model: Model, name: string)
	local torso = model:FindFirstChild("Torso")
	local angles = POSES[name]
	assert(torso and angles, model.Name .. ": no R6 torso or unknown pose " .. name)
	for joint, rest in REST do
		local m = torso:FindFirstChild(joint) :: Motor6D?
		if m then
			m.C0 = rest * CFrame.Angles(0, 0, math.rad(angles[joint] or 0))
		end
	end
	if name == "wave" then
		local m = torso:FindFirstChild("Right Shoulder") :: Motor6D
		table.insert(animators, RunService.RenderStepped:Connect(function()
			local swing = math.sin(os.clock() * 9) * 0.35 -- forearm-less R6: swing the raised arm sideways
			m.C0 = REST["Right Shoulder"] * CFrame.Angles(0, 0, math.rad(160)) * CFrame.Angles(swing, 0, 0)
		end))
	end
end

-- lights: every Light under the instance is enabled/disabled; parts with a "Glow" colour attribute turn Neon in that
-- colour when on, and dark glass (their "Off" colour attribute, else near-black) when off
local function setLights(path: string, on: boolean)
	local inst = find(path)
	assert(inst, "lights: not found: " .. path)
	local all = inst:GetDescendants()
	table.insert(all, inst)
	for _, d in all do
		if d:IsA("Light") then
			d.Enabled = on
		elseif d:IsA("BasePart") and d:GetAttribute("Glow") then
			d.Material = if on then Enum.Material.Neon else Enum.Material.Glass
			d.Color = if on then d:GetAttribute("Glow") else (d:GetAttribute("Off") or Color3.fromRGB(28, 30, 36))
		end
	end
end

local function applyLights(lights)
	for path, on in lights or {} do
		setLights(path, on)
	end
end

-- hidden: the whole character disappears (parts, decals); turn: degrees about Y from the facing it was built with
local function setHidden(model: Model, hidden: boolean)
	for _, d in model:GetDescendants() do
		if d:IsA("BasePart") or d:IsA("Decal") then
			d.LocalTransparencyModifier = if hidden then 1 else 0
		end
	end
end

local function turn(model: Model, deg: number)
	local base = model:GetAttribute("SM_BasePivot") :: CFrame?
	if not base then
		base = model:GetPivot()
		model:SetAttribute("SM_BasePivot", base)
	end
	local b = base :: CFrame
	model:PivotTo(CFrame.new(b.Position) * CFrame.Angles(0, math.rad(deg), 0) * b.Rotation)
end

function Shot.apply(plan)
	for _, c in animators do
		c:Disconnect()
	end
	table.clear(animators)
	for name, expr in plan.faces or {} do
		Faces.apply(workspace:WaitForChild(name) :: Model, expr)
	end
	for name, p in plan.poses or {} do
		pose(workspace:WaitForChild(name) :: Model, p)
	end
	for name, deg in plan.turns or {} do
		turn(workspace:WaitForChild(name) :: Model, deg)
	end
	for name, h in plan.hidden or {} do
		setHidden(workspace:WaitForChild(name) :: Model, h)
	end
	applyLights(plan.lights)
end

-- light cues fired during the move: {{at = 0..1, lights = {path = bool}}}, each once
local function cuesUpTo(plan, t: number, fired: { [number]: boolean })
	for i, cue in plan.light_cues or {} do
		if not fired[i] and t >= (cue.at or 0) then
			fired[i] = true
			applyLights(cue.lights)
		end
	end
end

-- aim point + facing of a target: a character aims at its head and faces where its root faces; a part at its centre
local function aimOf(target: string, aim: string?): (Vector3, Vector3)
	local inst = find(target)
	assert(inst, "camera target not found: " .. target)
	if inst:IsA("Model") then
		local root = (inst:FindFirstChild("HumanoidRootPart") or inst.PrimaryPart) :: BasePart?
		local head = inst:FindFirstChild("Head") :: BasePart?
		local torso = inst:FindFirstChild("Torso") :: BasePart?
		local at = if aim == "torso" and torso then torso.Position elseif head then head.Position else inst:GetPivot().Position
		local look = (if root then root.CFrame else inst:GetPivot()).LookVector
		return at, look
	end
	local p = inst :: BasePart
	return p.Position, p.CFrame.LookVector
end

local function vec(v): Vector3
	return Vector3.new(v[1], v[2], v[3])
end

local function ease(t: number): number
	return 0.5 - 0.5 * math.cos(math.pi * math.clamp(t, 0, 1))
end

-- camera CFrame at move progress t (0..1)
function Shot.cameraAt(c, t: number): CFrame
	local m = c.move or "push_in"
	local e = ease(t)
	local at: Vector3, from: Vector3
	if c.from then
		from = vec(c.from)
		at = if c.look then vec(c.look) else aimOf(c.target, c.aim)
	else
		local a, look = aimOf(c.target, c.aim)
		at = a + Vector3.new(0, c.aim_up or 0, 0)
		local flat = Vector3.new(look.X, 0, look.Z)
		flat = if flat.Magnitude > 1e-3 then flat.Unit else Vector3.new(0, 0, -1)
		local ang = c.angle or 0
		if m == "orbit" then
			ang += (c.amount or 20) * (e - 0.5)
		end
		local dir = CFrame.Angles(0, math.rad(ang), 0):VectorToWorldSpace(flat)
		local dist = c.dist or 6
		from = at + dir * dist + Vector3.new(0, c.height or 0.4, 0)
	end
	local off = from - at
	local dist = off.Magnitude
	local amt = c.amount or 0.22
	local right = off.Unit:Cross(Vector3.yAxis)
	if m == "push_in" then
		from = at + off * (1 - amt * e)
	elseif m == "pull_out" then
		from = at + off * (1 - amt * (1 - e))
	elseif m == "pan_left" or m == "pan_right" then
		local s = (if m == "pan_left" then 1 else -1) * amt * 0.6 * dist * (e - 0.5)
		from += right * s
		at += right * s
	elseif m == "tilt_up" or m == "tilt_down" then
		at += Vector3.new(0, (if m == "tilt_up" then 1 else -1) * amt * 0.7 * dist * (e - 0.5), 0)
	elseif m == "rise" or m == "drop" then
		from += Vector3.new(0, (if m == "rise" then 1 else -1) * amt * dist * (e - 0.5), 0)
	end
	return CFrame.lookAt(from, at)
end

local function flash(color: Color3, seconds: number)
	local gui = Instance.new("ScreenGui")
	gui.Name = "SM_Marker"
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.DisplayOrder = 1000
	local f = Instance.new("Frame")
	f.Size = UDim2.fromScale(1, 1)
	f.BackgroundColor3 = color
	f.BorderSizePixel = 0
	f.Parent = gui
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	task.wait(seconds)
	gui:Destroy()
end

-- lens: fov, optionally zooming to fov_end over the move (a reveal on something far away)
local function fovAt(c, t: number): number
	local f0 = c.fov or 50
	return if c.fov_end then f0 + (c.fov_end - f0) * ease(t) else f0
end

function Shot.still(plan, t: number?)
	Shot.apply(plan)
	cuesUpTo(plan, t or 0.5, {})
	camFov = fovAt(plan.camera, t or 0.5)
	camCF = Shot.cameraAt(plan.camera, t or 0.5)
	task.wait(0.5) -- textures (faces) load
	return "ok"
end

-- the move itself; blocks until the end marker is gone
function Shot.run(plan, seconds: number)
	Shot.apply(plan)
	camFov = fovAt(plan.camera, 0)
	camCF = Shot.cameraAt(plan.camera, 0)
	task.wait(0.8) -- recording warm-up + texture load
	flash(Color3.fromRGB(255, 0, 255), 0.25)
	local t0 = os.clock()
	local fired = {}
	while true do
		local t = (os.clock() - t0) / seconds
		cuesUpTo(plan, t, fired)
		camCF = Shot.cameraAt(plan.camera, t)
		camFov = fovAt(plan.camera, t)
		if t >= 1 then
			break
		end
		RunService.RenderStepped:Wait()
	end
	flash(Color3.fromRGB(0, 255, 0), 0.3)
	return string.format("%.2f", os.clock() - t0)
end

return Shot
