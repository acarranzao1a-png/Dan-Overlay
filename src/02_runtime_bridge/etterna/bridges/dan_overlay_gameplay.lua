--[[
    dan_overlay_gameplay.lua — Zero-Lag Gameplay Bridge for ScreenGameplay.
    Writes when the screen opens, once when the song starts to sound, and when it ends.
    Performs 0 disk writes and 0 CPU work while notes are actively falling: the song
    starts in the lead-in, and then the watch for it is removed.

    Only while a page of DanOverlay shows the live performance (it leaves WANTED_FILE),
    the judgements are counted too: six numbers in memory, and one short line of text at
    the end of a file that stays open, at most every TELL_EVERY seconds.  Nothing runs per
    frame, nothing is kept of a note, and without WANTED_FILE none of it exists.
--]]

local PRIMARY_FILE = "Save/DanOverlayGameplay.txt"
local COMPAT_FILE = "Save/DanielGameplay.txt"
local EVAL_FILE = "Save/DanOverlayEval.txt"
local WANTED_FILE = "Save/DanOverlayWants.txt"
local HITS_FILE = "Save/DanOverlayHits.txt"
local TELL_EVERY = 0.35
local WRITE_STREAMED = 6        -- RageFile's WRITE + STREAMED: the file itself, no copy to rename

local function getRate()
    local ok, value = pcall(function()
        if getCurRateValue then return getCurRateValue() end
        if getCurRate then return getCurRate() end
        return 1.0
    end)
    if ok and type(value) == "number" and value > 0 then
        return value
    end
    return 1.0
end

local function musicSeconds()
    local ok, value = pcall(function()
        return GAMESTATE:GetCurMusicSeconds()
    end)
    if ok and type(value) == "number" then
        return value
    end
    return nil
end

-- Which play it is: its two files say the same.  A theme can load this file twice in one
-- screen: both copies share it, and only the first one counts
local play, first = "", true
local function newPlay()
    local now = GetTimeSinceStart and GetTimeSinceStart() or 0
    local other = rawget(_G, "DanOverlayPlay")
    if other and now - other.at < 3 then
        play, first = other.id, false
    else
        play, first = os.time() .. "-" .. math.random(1000, 9999), true
        rawset(_G, "DanOverlayPlay", {at = now, id = play})
    end
end

-- started: the song is sounding, so music_seconds is its real position now.
-- DanOverlay counts from it by the clock (the file's own time says when)
local function writeGameplayState(playing, started)
    local seconds = musicSeconds() or 0.0

    local rate = getRate()

    local output =
        "playing=" .. (playing and "1" or "0") .. "\n" ..
        "started=" .. (started and "1" or "0") .. "\n" ..
        "music_seconds=" .. tostring(seconds) .. "\n" ..
        "rate=" .. tostring(rate) .. "\n" ..
        "play=" .. play .. "\n"

    pcall(function()
        File.Write(PRIMARY_FILE, output)
        File.Write(COMPAT_FILE, output)
        if playing and not started then
            -- Invalidate stale evaluation file on new play session start
            File.Write(EVAL_FILE, "state=2\n")
        end
    end)
end

-- ── the judgements, for the live performance ─────────────────────────────────
-- Each note goes where osu!mania would put it at OD 8, by its milliseconds: the same
-- hits are worth the same dan in both games, with any judge.  Etterna's own percentage
-- goes along, to be shown.
local out = nil                                 -- the open file; nil: nobody wants it
local best, good, okay, bad, worse, miss = 0, 0, 0, 0, 0, 0     -- 300g, 300, 200, 100, 50, miss
local wife, waiting = 0, false

local function wanted()
    local ok, on = pcall(function()
        local said = File.Read(WANTED_FILE)
        local till = said and tonumber(string.match(said, "until=(%d+)"))
        return till ~= nil and os.time() < till
    end)
    return ok and on
end

local function tell()
    waiting = false
    if out then
        out:Write(string.format("%d %d %d %d %d %d %.4f\n", best, good, okay, bad, worse, miss, wife))
        out:Flush()
    end
end

local function openHits()
    if not first then return end
    pcall(function()
        local judge = math.max(4, math.min(9, GetTimingDifficulty and GetTimingDifficulty() or 4))
        local file = RageFileUtil.CreateRageFile()
        if file:Open(HITS_FILE, WRITE_STREAMED) then
            out = file
            out:Write("hits play=" .. play .. " judge=" .. judge .. "\n")
            out:Flush()
        else
            file:destroy()
        end
    end)
end

local function closeHits()
    rawset(_G, "DanOverlayPlay", nil)
    if not out then return end
    if waiting then pcall(tell) end
    local file = out
    out = nil
    pcall(function() file:destroy() end)
end

local function onJudgment(self, params)
    if not out then return end
    local hold = params.HoldNoteScore
    if hold then
        -- osu!mania gives 50 at most to a long note that was let go
        if hold == "HoldNoteScore_LetGo" then
            if best > 0 then best, worse = best - 1, worse + 1
            elseif good > 0 then good, worse = good - 1, worse + 1 end
        end
    elseif params.TapNoteScore ~= "TapNoteScore_HitMine" and params.TapNoteScore ~= "TapNoteScore_AvoidMine" then
        local ms = params.Offset
        if ms and ms < 0 then ms = -ms end
        if not ms or ms > 127 then miss = miss + 1
        elseif ms <= 16 then best = best + 1
        elseif ms <= 40 then good = good + 1
        elseif ms <= 73 then okay = okay + 1
        elseif ms <= 103 then bad = bad + 1
        else worse = worse + 1 end
    end
    wife = params.WifePercent or wife
    if not waiting then
        waiting = true
        self:sleep(TELL_EVERY):queuecommand("Tell")
    end
end

-- the game only calls onJudgment for each note if somebody is going to look at it
local counting = wanted()

local t = Def.ActorFrame {
    BeginCommand = function(self)
        newPlay()
        -- The screen opens: the position is still the one of the menu's preview
        writeGameplayState(true, false)
        if counting then openHits() end

        -- The song starts: its position moves forward steadily for a moment
        local last, running, done = nil, 0, false
        self:SetUpdateFunction(function(actor)
            if done then return end
            local now = musicSeconds()
            if now and last and now >= last and now - last < 0.25 then
                running = running + (now - last)
            else
                running = 0
            end
            last = now
            if running >= 0.3 then
                done = true
                writeGameplayState(true, true)
                actor:SetUpdateFunction(nil)
            end
        end)
    end,

    -- Write once when gameplay ends: at the end of the song, or left with Esc
    OffCommand = function(self) closeHits() writeGameplayState(false, false) end,
    CancelCommand = function(self) closeHits() writeGameplayState(false, false) end
}

if counting then
    t.JudgmentMessageCommand = onJudgment
    t.TellCommand = function() pcall(tell) end
    t.EndCommand = closeHits
end

return t
