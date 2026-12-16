--!strict
-- story-machine face expressions for R6 avatars. Lives in ReplicatedStorage.SM_Faces.
-- The faces are our own art (sm/roblox_faces.py), installed into Studio's content folder (not uploaded to Roblox)
-- and set as the head's `face` Decal, so they wrap onto the curved head mesh like a real face.
--   Faces.apply(character, "worried")   -- swap the expression
--   Faces.apply(character, "default")   -- the avatar's own face back
-- The shot script calls apply() on the client before each move (story.json shot "faces": {"<char>": "<expr>"}).

local Faces = {}

Faces.EXPRESSIONS = { "neutral", "worried", "sad", "scared", "shocked", "happy", "laugh", "angry", "smirk" }
local KNOWN: { [string]: boolean } = {}
for _, e in Faces.EXPRESSIONS do
	KNOWN[e] = true
end

-- folder of the installed faces (sm_faces/<hash>/, from roblox_faces.install()), set as this module's "Root"
-- attribute: Studio caches rbxasset files by path, so every redraw gets a new folder
local function root(): string
	local r = script:GetAttribute("Root")
	assert(type(r) == "string", "SM_Faces has no Root attribute: run python -m sm.roblox_faces and set it")
	return r
end

function Faces.apply(character: Model, expression: string)
	-- R15 avatars from run.py build carry the face on a classic head welded over the dynamic head (SM_FaceHead)
	local head = (character:FindFirstChild("SM_FaceHead") or character:FindFirstChild("Head")) :: BasePart
	assert(head, character.Name .. " has no Head")
	local decal = head:FindFirstChild("face") :: Decal?
	if not decal then
		local d = Instance.new("Decal")
		d.Name = "face"
		d.Face = Enum.NormalId.Front
		d.Parent = head
		decal = d
	end
	local face = decal :: Decal
	if face:GetAttribute("SM_OrigFace") == nil then
		face:SetAttribute("SM_OrigFace", face.Texture)
	end
	if expression == "default" then
		face.Texture = face:GetAttribute("SM_OrigFace") :: string
	else
		assert(KNOWN[expression], "unknown expression: " .. expression)
		face.Texture = root() .. expression .. ".png"
	end
	character:SetAttribute("SM_Face", expression)
end

return Faces
