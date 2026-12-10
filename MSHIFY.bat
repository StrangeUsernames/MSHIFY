@echo off
rem ==========================================================================
rem  MSHIFY - game models to SWBF .msh, and .msh beautifier
rem
rem  Keep this file next to mshify.py. Needs Python 3 (python.org).
rem   1  Star Wars: The Force Unleashed (Wii) levels, from the game files
rem   2  FBX / glTF / GLB / OBJ / GTO files (levels or single models)
rem   3  characters: rigged models to skinned .msh
rem   4  beautify .msh files: materials, textures, incans, collision / sv / LODs
rem   5  MSH editor (mshify_editor.html in Edge / Chrome)
rem   6  scale a whole world (models + object positions)
rem   7  scale the .msh files of a folder (models only)
rem   S  LEGO Star Wars: The Skywalker Saga (via the LSWTSS Level Exporter + Blender)
rem   B  Star Wars Battlefront (2015) / II (2017) levels exported with Frosty Editor
rem  Writes .msh (+ .tga, .odf) and a ZeroEditor / WorldEdit .wld with the
rem  placements.
rem ==========================================================================
rem  Run inside "cmd /k" so the window stays open (with the error visible) if the script ever stops.
if /i "%~1"=="--inner" goto :inner_start
cmd /k ""%~f0" --inner"
exit /b
:inner_start
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title MSHIFY
cd /d "%~dp0"

for /F "delims=#" %%E in ('"prompt #$E# & for %%E in (1) do rem"') do set "ESC=%%E"
set "R=%ESC%[0m"
set "ACC=%ESC%[96m"
set "TTL=%ESC%[1;96m"
set "KEY=%ESC%[1;97m"
set "DIM=%ESC%[90m"
set "OK=%ESC%[92m"
set "WRN=%ESC%[93m"
set "ERR=%ESC%[91m"

set "SCRIPT=%~dp0mshify.py"
if exist "%~dp0mshify_new.py" set "SCRIPT=%~dp0mshify_new.py"
set "SETTINGS=%~dp0MSHIFY.ini"
if not exist "%SETTINGS%" if exist "%~dp0Game_to_MSH.ini" copy /y "%~dp0Game_to_MSH.ini" "%SETTINGS%" >nul

rem ---------------------------------------------------------------- checks --
call :banner
if not exist "%SCRIPT%" goto :no_script
call :find_python
if not defined PY goto :no_python

set "LAST_PROPS="
set "LAST_OUT="
set "LAST_SCENE="
set "LAST_TEX="
set "LAST_BEAUT="
set "LAST_WORLD="
set "LAST_ANIMS="
set "LAST_AUDIO="
set "LAST_LP="
set "LAST_LP2="
set "LAST_FB="
set "LAST_LSWGAME="
if exist "%SETTINGS%" for /f "usebackq tokens=1* delims==" %%A in ("%SETTINGS%") do set "LAST_%%A=%%B"
set "PROPS="
set "SCENE="
set "TEXDIR="
set "BEAUT="
set "WORLD="

rem -------------------------------------------------------------- 0. Menu --
:menu
set "GOHOME="
set "GAMEHINT="
set "GAMEID="
set "WORLD="
set "MERGE="
call :banner
call :step 0 "What do you want to do?"
echo     %KEY%1%R%  Star Wars: The Force Unleashed %DIM%(Wii)%R% levels
echo        %DIM%from the PropData folder: .BPK archives + *_lv3.bni level files%R%
echo.
echo     %KEY%2%R%  Model / level files:  %KEY%FBX%R%  %KEY%glTF / GLB%R%  %KEY%OBJ%R%  %KEY%GTO%R%
echo        %DIM%e.g. the FBX levels made for Jedi Alliance, Lethal Alliance,%R%
echo        %DIM%LEGO Star Wars III, Republic Heroes, or anything from Blender%R%
echo.
echo     %KEY%3%R%  Characters / player models  %DIM%(rigged: skeleton + skin weights)%R%
echo        %DIM%TFU Wii .mdl with a skeleton, FBX or glTF with an armature%R%
echo.
echo     %KEY%4%R%  Beautify .msh files  %DIM%(no Blender needed)%R%
echo        %DIM%materials, normal / spec maps, glass, glow, incans, collision_ / sv_ / LODs%R%
echo.
echo     %KEY%6%R%  Scale a whole world  %DIM%- every .msh and the object positions in its .wld%R%
echo     %KEY%7%R%  Scale .msh files in a folder  %DIM%- models only, each about its own origin%R%
echo.
echo     %KEY%8%R%  Edit an existing world  %DIM%- sky, dome, lights, effects, music, terrain, doors,%R%
echo        %DIM%destructibles, turrets, ships, elevators, pickups - from the game it was made from%R%
echo     %KEY%W%R%  World files from a stock world  %DIM%- terrain, sky + dome, fx, req, layers, boundary ^(GEO, TAT ...^)%R%
echo        %DIM%so a converted level opens in WorldEdit and munges like a stock world%R%
echo     %KEY%N%R%  Rename a world  %DIM%- e.g. 018 -^> NAR: folder, files, scripts, mission.req, addme%R%
echo.
echo   %ACC%Levels from other games%R%  %DIM%^(game files read directly, no Blender^)%R%
echo     %KEY%X%R%  Force Unleashed - Xbox 360  %DIM%^(.lp level packs^)%R%
echo     %KEY%U%R%  Force Unleashed 2 - Xbox 360  %DIM%^(.lp.wad level packs, Endor DLC folder^)%R%
echo     %KEY%P%R%  Force Unleashed - PC  %DIM%^(.gto models^)%R%
echo     %KEY%T%R%  Force Unleashed 2 - Wii  %DIM%^(Extracted\world\*_wii.lvl^)%R%
echo     %KEY%L%R%  LEGO Star Wars - The Complete Saga  %DIM%^(.gsc^)%R%
echo     %KEY%C%R%  LEGO Star Wars III - The Clone Wars  %DIM%^(.gsc^)%R%
echo     %KEY%R%R%  Republic Commando  %DIM%^(.ctm maps^)%R%
echo     %KEY%E%R%  Revenge of the Sith - Xbox  %DIM%^(res_*.pak^)%R%
echo     %KEY%B%R%  Star Wars Battlefront I ^& II  %DIM%^(2015 / 2017, Frostbite - exported with Frosty Editor^)%R%
echo     %KEY%J%R%  Jedi Outcast / Jedi Academy  %DIM%^(.bsp maps in .pk3 / .zip / .rar / .7z^)%R%
echo     %KEY%Y%R%  Force Unleashed - Xbox 360 players  %DIM%^(costume packs -^> SWBF2 soldier msh, stock skeleton^)%R%
echo     %KEY%S%R%  LEGO Star Wars - The Skywalker Saga  %DIM%^(PC, GAME.DAT - via the LSWTSS Level Exporter + Blender^)%R%
echo.
echo     %KEY%Q%R%  quit
echo.
choice /c 1234678XPTLCREUNBJYSWQ /n /m "   Choose [1-8 / letter / Q] "
if errorlevel 22 goto :quit
if errorlevel 21 goto :tpl_in
if errorlevel 20 goto :lsw_in
if errorlevel 19 goto :tfup_in
if errorlevel 18 goto :g_jk
if errorlevel 17 goto :fb_in
if errorlevel 16 goto :ren_in
if errorlevel 15 goto :x360b_in
if errorlevel 14 goto :g_rots
if errorlevel 13 goto :g_rc
if errorlevel 12 goto :g_lego_cw
if errorlevel 11 goto :g_lego_tcs
if errorlevel 10 goto :g_tfu2
if errorlevel 9 goto :g_tfupc
if errorlevel 8 goto :x360_in
if errorlevel 7 goto :env_in
if errorlevel 6 goto :scalemsh_in
if errorlevel 5 goto :scale_in
if errorlevel 4 goto :beaut_in
if errorlevel 3 goto :char_in
if errorlevel 2 goto :scene_in
goto :step_props

rem ------------------------------------------------------- other games --
rem  each sets a hint + the usual folder, then uses option 2's file flow (X has its own steps below)
:g_rots
set "GAMEID=rots"
set "GAMEHINT=Revenge of the Sith: GameData\pak - pick the res_*.pak levels, the _segNN files are read with them."
set "_GD=D:\Games\LucasArts\Star Wars Episode III Revenge of the Sith\GameData\pak"
goto :g_go
:g_tfupc
set "GAMEID=gto"
set "GAMEHINT=Force Unleashed PC: pick the envArt .gto files or a level exported from Blender."
set "_GD=%USERPROFILE%\Game Assets\Force Unleashed PC_XBOX\Models"
if not exist "%_GD%" set "_GD=%USERPROFILE%\Game Assets\Force Unleashed PC_XBOX\Models"
goto :g_go
:g_tfu2
set "GAMEID=tfu2wii"
set "GAMEHINT=Force Unleashed 2 Wii: Extracted\world - pick the *_wii.lvl level numbers."
set "_GD=%USERPROFILE%\Game Assets\Force Unleashed 2 Wii\Extracted\world"
goto :g_go
:g_rc
set "GAMEID=rc"
set "GAMEHINT=Republic Commando: GameData\Maps\*.ctm - read with the game's StaticMeshes and Textures packages."
set "_GD=C:\Program Files (x86)\Steam\steamapps\common\Star Wars Republic Commando\GameData\Maps"
goto :g_go
:g_lego_tcs
set "GAMEID=lego_tcs"
set "GAMEHINT=LEGO Star Wars - The Complete Saga: the LEVELS folder - pick the .gsc files."
set "_GD=D:\Games\LucasArts\LEGO Star Wars The Complete Saga\LEVELS"
if not exist "%_GD%" set "_GD=D:\Games\LucasArts\LEGO Star Wars The Complete Saga"
goto :g_go
:g_lego_cw
set "GAMEID=lego_cw"
set "GAMEHINT=LEGO Star Wars III - The Clone Wars: the LEVELS folder - pick the .gsc files."
set "_GD=D:\Games\LucasArts\LEGO Star Wars III The Clone Wars\LEVELS"
if not exist "%_GD%" set "_GD=D:\Games\LucasArts\LEGO Star Wars III The Clone Wars"
goto :g_go
:g_jk
set "GAMEID=jk"
set "GAMEHINT=Jedi Outcast / Jedi Academy: a map's .pk3 / .zip / .rar / .7z (or a folder of them, or a .bsp). Textures, shaders, models and effects the map reuses come from the installed games' base pk3s. Answer Y to vertex colours (the lightmaps)."
set "_GD="
goto :g_go
:g_go
if exist "%_GD%" set "LAST_SCENE=%_GD%"
goto :scene_in

rem ---------------------------------------------- W: world files from a stock world --
:tpl_in
call :banner
call :step 1 "Which world?"
echo   %DIM%A world MSHIFY made ^(the folder with msh, odf and world1^). It gets the stock world's%R%
echo   %DIM%terrain textures, sky + dome, fx, .req, layers ^(Conquest, CTF^), a boundary round the level%R%
echo   %DIM%and a flat terrain under it - renamed to the world. The .wld gets the header WorldEdit wants.%R%
echo.
if defined LAST_WORLD call :show "  Last used:  " LAST_WORLD
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder WORLD "Select the converted world folder" 0 LAST_WORLD
if defined GOHOME goto :menu
if not defined WORLD goto :menu
echo.
echo   %DIM%Template:%R%  %KEY%geo%R% Geonosis   %KEY%tat%R% Tatooine   %KEY%kam%R% Kamino   %KEY%kas%R% Kashyyyk   %KEY%nab%R% Naboo   %KEY%yav%R% Yavin   %KEY%end%R% Endor   %KEY%hot%R% Hoth
echo   %DIM%or paste a stock world1 folder%R%
set "TPL="
set /p "TPL=   Template %DIM%[Enter = geo]%R% %ACC%>%R% "
if /i "%TPL%"=="H" goto :menu
if not defined TPL set "TPL=geo"
call :save_settings
echo.
%PY% "%SCRIPT%" world-template "%WORLD%" --template "%TPL%"
echo.
echo   %DIM%Tip: option 8 ^> Terrain under the level fits the flat terrain to the level's floors.%R%
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit

rem ---------------------------------------------- S: LEGO Star Wars - The Skywalker Saga --
:lsw_in
set "GAMEID=lswtss"
call :banner
call :step 1 "Which Skywalker Saga level?"
echo   %DIM%Reads your installed game ^(the folder with GAME.DAT, found through Steam^) with the%R%
echo   %DIM%LSWTSS Level Exporter ^(next to MSHIFY^). Each level: the exporter decodes it, Blender builds%R%
echo   %DIM%a .blend ^(kept in Documents\LSWTSS Exports^), then MSHIFY makes the SWBF2 world from it.%R%
echo   %DIM%The first time indexes the game archives ^(a few minutes, several GB of cache^).%R%
echo.
echo   %DIM%Type a WORD from a level name to narrow the list ^(not a folder^), e.g.%R%  %KEY%tatooine%R%  %KEY%kachirho%R%  %KEY%episode_4%R%
echo   %KEY%[Enter]%R% the whole list ^(601 levels - a word is easier^)
set "LSWQ="
set /p "LSWQ=  %ACC%>%R% "
if /i "%LSWQ%"=="H" goto :menu
set "LSWGAME=%LAST_LSWGAME%"
if not defined LSWGAME if exist "Y:\Games\LucasArts\LEGO Star Wars - The Skywalker Saga\" set "LSWGAME=Y:\Games\LucasArts\LEGO Star Wars - The Skywalker Saga"
:lsw_list
echo.
%PY% "%SCRIPT%" lswtss --list --search "%LSWQ%" --game "%LSWGAME%"
if errorlevel 4 goto :lsw_game
if errorlevel 3 (
    echo.
    echo   %ERR%No level matches that.%R%
    call :pause_short
    goto :lsw_in
)
if errorlevel 2 (
    echo.
    echo   %ERR%See the message above - the exporter, the game or Blender was not found.%R%
    call :pause_short
    goto :menu
)
echo.
echo   %DIM%Level numbers, e.g.%R%  %KEY%12%R%  or  %KEY%3,7%R%  or  %KEY%10-14%R%   %DIM%^(big hub planets take 15-30 minutes each^)%R%
set "LSWLEVELS="
set /p "LSWLEVELS=  %ACC%>%R% "
if /i "%LSWLEVELS%"=="H" goto :menu
if not defined LSWLEVELS goto :lsw_in
goto :lsw_out

:lsw_game
echo.
echo   %DIM%Pick the Skywalker Saga install folder - the one with GAME.DAT and LEVELS%R%
echo   %DIM%^(picking LEVELS or another folder inside it works too^).%R%
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder LSWGAME "Select the LEGO Star Wars - The Skywalker Saga folder" 0 LAST_LSWGAME
if defined GOHOME goto :menu
if not defined LSWGAME goto :menu
set "LAST_LSWGAME=%LSWGAME%"
call :save_settings
goto :lsw_list

:lsw_out
call :banner
call :step 2 "Where should the worlds be saved?"
call :name_note
echo   %DIM%Each level gets ^<level^>\msh, \odf and \world1\^<level^>.wld ^(+ .LGT with the level's lights^)%R%
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the converted levels" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :lsw_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
echo.
choice /c YNH /n /m "   Use normal maps (SWBF2 Normalmapped materials)?                [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "NMAPS=1"
if errorlevel 2 set "NMAPS=0"
choice /c YNH /n /m "   Make the .blend again if it was made before?                   [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "LSWRB="
if not errorlevel 2 set "LSWRB=--rebuild"
echo.
call :ask_scale lswtss 1 1 ""
if /i "%SCALE%"=="H" goto :menu
call :save_settings
call :banner
call :step 3 "Converting"
%PY% "%SCRIPT%" lswtss "%OUT%" --levels "%LSWLEVELS%" --game "%LSWGAME%" --normalmaps %NMAPS% --scale %SCALE% %LSWRB%
echo.
choice /c YNH /n /m "   Open the output folder?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 start "" explorer "%OUT%"
goto :menu

rem ---------------------------------------------- Y: Force Unleashed 360 players --
:tfup_in
call :banner
call :step 1 "Where are the Force Unleashed Xbox 360 player packs?"
echo   %DIM%The LevelPacks folder ^(its player subfolder is used^), the player folder, or one%R%
echo   %DIM%player*.actor.xml_x360.lp. Each costume becomes a SWBF2 soldier .msh rigged to the stock%R%
echo   %DIM%skeleton ^(bone_root, bone_pelvis ...^), so the game's animation banks play on it.%R%
echo.
if not defined LAST_LP if exist "%USERPROFILE%\Game Assets\Force Unleashed PC_XBOX\LevelPacks" set "LAST_LP=%USERPROFILE%\Game Assets\Force Unleashed PC_XBOX\LevelPacks"
if defined LAST_LP call :show "  Last used:  " LAST_LP
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder / file path
call :ask_folder LP "Select the LevelPacks or player folder" 0 LAST_LP
if defined GOHOME goto :menu
if not defined LP goto :tfup_in
if not exist "%LP%" goto :tfup_in
set "LAST_LP=%LP%"
set "TFUP_SRC=%LP%"
if exist "%LP%\player\" set "TFUP_SRC=%LP%\player"

:tfup_files
call :banner
call :step 2 "Which costumes?"
%PY% "%SCRIPT%" tfu-players "%TFUP_SRC%" --list
if errorlevel 3 (
    echo.
    echo   %ERR%No player*.actor.xml_x360.lp packs were found there.%R%
    call :pause_short
    goto :tfup_in
)
echo.
echo   %KEY%[Enter]%R% all     or numbers, e.g.  %KEY%1,3%R%  or  %KEY%2-9%R%
set "FILES="
set /p "FILES=  %ACC%>%R% "
if /i "%FILES%"=="H" goto :menu
if not defined FILES set "FILES=A"

:tfup_out
call :banner
call :step 3 "Where should the side files go?"
echo   %DIM%   msh\   tfu_hero_^<costume^>.msh ^(+ _low1^), hand-held models, .tga textures%R%
echo   %DIM%   odf\   tfu_hero_^<costume^>.odf%R%
echo   %DIM%   A side folder such as data_ABC\Sides\TFU works directly.%R%
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the player models" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :tfup_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
choice /c YNH /n /m "   Use normal maps (SWBF2 Normalmapped materials)?                [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "NMAPS=1"
if errorlevel 2 set "NMAPS=0"
call :save_settings
call :banner
call :step 4 "Converting"
%PY% "%SCRIPT%" tfu-players "%TFUP_SRC%" "%OUT%" --files "%FILES%" --normalmaps %NMAPS%
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo   %ERR%The converter stopped with an error ^(code %RC%^). See the messages above.%R%
choice /c YNH /n /m "   Open the output folder?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 start "" explorer "%OUT%"
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit

:x360_in
set "GAMEID=tfu360"
call :banner
call :step 1 "Where are the Force Unleashed Xbox 360 level packs?"
echo   %DIM%The disc's LevelPacks folder ^(.lp files^), or a ^<level^>_data folder the exporter made%R%
echo   %DIM%with -keep-data. Needs "TFU360 Level Exporter.exe" ^(found next to MSHIFY or in Game Assets^).%R%
echo.
if defined LAST_LP call :show "  Last used:  " LAST_LP
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder LP "Select the LevelPacks folder (.lp files)" 0 LAST_LP
if defined GOHOME goto :menu
if not defined LP goto :x360_in
if not exist "%LP%" goto :x360_in
set "LAST_LP=%LP%"
set "X360LEVELS="
if exist "%LP%\manifest.json" goto :x360_out
echo.
%PY% "%SCRIPT%" x360 "%LP%" "%TEMP%" --list
echo.
echo   %DIM%Type the level name^(s^), comma separated, e.g.%R%  %KEY%kashyyyk_act2_x360%R%
set /p "X360LEVELS=  %ACC%>%R% "
if /i "%X360LEVELS%"=="H" goto :menu
if not defined X360LEVELS goto :x360_in

:x360_out
call :banner
call :step 2 "Where should the worlds be saved?"
call :name_note
echo   %DIM%Each level gets ^<level^>\msh, \odf and \world1\^<level^>.wld%R%
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the converted levels" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :x360_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
echo.
call :ask_scale "%GAMEID%" 1 1 ""
if /i "%SCALE%"=="H" goto :menu
call :save_settings
call :banner
call :step 3 "Converting"
if defined X360LEVELS (
    %PY% "%SCRIPT%" x360 "%LP%" "%OUT%" --levels "%X360LEVELS%" --scale %SCALE%
) else (
    %PY% "%SCRIPT%" x360 "%LP%" "%OUT%" --scale %SCALE%
)
echo.
pause
goto :menu

rem ---- U: Force Unleashed 2 Xbox 360 (.lp.wad packs + loose DLC folders) ----
:x360b_in
set "GAMEID=tfu2_360"
call :banner
call :step 1 "Where are the Force Unleashed 2 Xbox 360 level packs?"
echo   %DIM%The LevelPacks folder ^(*_x360.lp.wad files - an extracted DLC folder like "Endor DLC"%R%
echo   %DIM%inside it is found too^), or a ^<level^>_data folder the exporter made.%R%
echo   %DIM%Needs "TFU360 Level Exporter.exe" v0.2 or newer ^(it is next to MSHIFY^).%R%
echo.
if not defined LAST_LP2 if exist "%USERPROFILE%\Game Assets\Force Unleashed 2 PC_XBOX\LevelPacks" set "LAST_LP2=%USERPROFILE%\Game Assets\Force Unleashed 2 PC_XBOX\LevelPacks"
if defined LAST_LP2 call :show "  Last used:  " LAST_LP2
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder LP "Select the TFU2 LevelPacks folder (.lp.wad files)" 0 LAST_LP2
if defined GOHOME goto :menu
if not defined LP goto :x360b_in
if not exist "%LP%" goto :x360b_in
set "LAST_LP2=%LP%"
set "X360LEVELS="
if exist "%LP%\manifest.json" goto :x360_out
echo.
%PY% "%SCRIPT%" x360 "%LP%" "%TEMP%" --list
echo.
echo   %DIM%Type the level name^(s^), comma separated, e.g.%R%  %KEY%dag_1_x360%R%  %DIM%or%R%  %KEY%Endor1_x360%R%
set /p "X360LEVELS=  %ACC%>%R% "
if /i "%X360LEVELS%"=="H" goto :menu
if not defined X360LEVELS goto :x360b_in
goto :x360_out

rem ---- B: Star Wars Battlefront (2015) / Battlefront II (2017) - Frostbite, through Frosty Editor ----
:fb_in
call :banner
call :step 1 "Star Wars Battlefront I and II  - Frostbite"
echo   %DIM%MSHIFY cannot open the Frostbite game data itself ^(cas / superbundles^). Frosty Editor does:%R%
echo   %DIM%  1. Start Frosty Editor with the game's profile ^(C:\Program Files\EA Games\STAR WARS Battlefront ...^)%R%
echo   %DIM%  2. Tools - %R%%KEY%Bulk Level Export ^(XML + FBX^)%R%%DIM%: start asset = the level ^(e.g. Levels\...\Level_Name^),%R%
echo   %DIM%     tick Follow references, Export referenced meshes as FBX, LOD0 only, Expand static model groups%R%
echo   %DIM%     and Export textures ^(png^). Raise Max reference depth if props are missing.%R%
echo   %DIM%  3. Come back here, press F and pick that output folder ^(or its number below^).%R%
echo   %DIM%     MSHIFY places every object and rebuilds the textures for SWBF2:%R%
echo   %DIM%     colour + smoothness / packed normal maps / AO -^> SWBF2 diffuse + normal .tga%R%
echo.
%PY% "%SCRIPT%" frostbite-scan "%LAST_FB%"
echo.
echo   %ACC%Battlefront II ^(2017^) and Battlefront ^(2015^) through SWBF2Dump ^(no Frosty window / viewport^)%R%
%PY% "%SCRIPT%" swbf2 --status
echo.
echo   %KEY%numbers%R% e.g. 1 or 1,3   %KEY%S1%R% an extracted BF2 level   %KEY%D%R% extract a level with SWBF2Dump
echo   %KEY%F%R% pick an export folder   %KEY%I%R% install LevelEditorPlugin   %KEY%O%R% open Frosty Editor   %KEY%H%R% menu
set "FBPICK="
set "SWSCENE="
set "SWEXPORT="
set /p "FBPICK=  %ACC%>%R% "
if not defined FBPICK goto :fb_in
if /i "%FBPICK%"=="H" goto :menu
if /i "%FBPICK%"=="D" goto :sw_list
if /i "%FBPICK:~0,1%"=="S" (
    set "SWSCENE=%FBPICK%"
    set "FBPICK="
    goto :fb_opts
)
if /i "%FBPICK%"=="I" goto :fb_install
if /i "%FBPICK%"=="O" goto :fb_open
if /i "%FBPICK%"=="F" goto :fb_browse
set "FBLEVELS="
goto :fb_opts

:sw_list
echo.
echo   %KEY%1%R%  Star Wars Battlefront II ^(2017^)     %KEY%2%R%  Star Wars Battlefront ^(2015^)
choice /c 12H /n /m "   Which game? [1 / 2 / H] "
if errorlevel 3 goto :menu
set "SWYEAR=2017"
if errorlevel 2 set "SWYEAR=2015"
echo.
%PY% "%SCRIPT%" swbf2 --list --year %SWYEAR%
if errorlevel 1 (
    pause
    goto :fb_in
)
echo.
echo   %DIM%Type the level number^(s^) to extract and convert, e.g. 12 or 3,7%R%
set "SWEXPORT="
set /p "SWEXPORT=  %ACC%>%R% "
if not defined SWEXPORT goto :fb_in
if /i "%SWEXPORT%"=="H" goto :menu
set "FBPICK="
goto :fb_opts

:fb_browse
echo   %DIM%The Bulk Level Export output folder ^(with bulk_export_log.txt^) - or paste a path%R%
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used
call :ask_folder FBDIR "Select the Frosty level export folder" 0 LAST_FB
if not defined FBDIR goto :fb_in
if not exist "%FBDIR%" goto :fb_in
set "LAST_FB=%FBDIR%"
set "FBLEVELS=%FBDIR%"
set "FBPICK="
goto :fb_opts

:fb_install
echo.
%PY% "%SCRIPT%" frostbite x x --install-plugin
echo   %DIM%Restart Frosty Editor so it loads the plugin.%R%
pause
goto :fb_in

:fb_open
set "_FROSTY="
for %%D in ("%ProgramFiles%\FrostyEditor" "%ProgramFiles%\Frosty Editor" "%ProgramFiles(x86)%\FrostyEditor") do if exist "%%~D\FrostyEditor.exe" set "_FROSTY=%%~D"
if defined MSHIFY_FROSTY if exist "%MSHIFY_FROSTY%\FrostyEditor.exe" set "_FROSTY=%MSHIFY_FROSTY%"
if not defined _FROSTY (
    echo   %ERR%Frosty Editor not found - set MSHIFY_FROSTY to its folder.%R%
    pause
    goto :fb_in
)
start "" /d "%_FROSTY%" "%_FROSTY%\FrostyEditor.exe"
goto :fb_in

:fb_opts
call :banner
call :step 2 "Options"
echo   %KEY%1%R%  Terrain chunks as models  %DIM%^(TerrainChunks\*.ply - option 8 can also build a SWBF .ter^)%R%   %OK%on%R%
echo   %KEY%2%R%  Normal maps' green flipped  %DIM%^(only if bumps look inverted in game^)%R%   %DIM%off%R%
echo   %KEY%3%R%  Mirror the level on X  %DIM%^(only if the level comes out mirrored^)%R%   %DIM%off%R%
echo.
echo   %DIM%Type the numbers to switch, or press Enter to keep these.%R%
set "FBT=1"
set "FBG=0"
set "FBM=0"
set "_IN="
set /p "_IN=  %ACC%>%R% "
if /i "%_IN%"=="H" goto :menu
if defined _IN (
    echo %_IN%| find "1" >nul && set "FBT=0"
    echo %_IN%| find "2" >nul && set "FBG=1"
    echo %_IN%| find "3" >nul && set "FBM=1"
)

:fb_out
call :banner
call :step 3 "Where should the worlds be saved?"
call :name_note
echo   %DIM%Each level gets ^<level^>\msh, \odf and \world1\^<level^>.wld ^(+ .LGT with the level's lights^)%R%
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the converted levels" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :fb_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
echo.
call :ask_scale frostbite 1 1 ""
if /i "%SCALE%"=="H" goto :menu
call :save_settings
call :banner
call :step 4 "Converting"
if defined SWSCENE goto :sw_run_scene
if defined SWEXPORT goto :sw_run_export
if defined FBPICK (
    %PY% "%SCRIPT%" frostbite "" "%OUT%" --pick "%FBPICK%" --terrain %FBT% --flip-green %FBG% --mirror %FBM% --scale %SCALE%
) else (
    %PY% "%SCRIPT%" frostbite "%FBLEVELS%" "%OUT%" --terrain %FBT% --flip-green %FBG% --mirror %FBM% --scale %SCALE%
)
echo.
pause
goto :menu
:sw_run_scene
%PY% "%SCRIPT%" swbf2 "%OUT%" --pick-scene "%SWSCENE%" --terrain %FBT% --flip-green %FBG% --scale %SCALE%
echo.
pause
goto :menu
:sw_run_export
%PY% "%SCRIPT%" swbf2 "%OUT%" --export "%SWEXPORT%" --year %SWYEAR% --terrain %FBT% --flip-green %FBG% --scale %SCALE%
echo.
pause
goto :menu

rem ---- option 8 for a world made from another game (option 2 / 9) ----
:env_other
call :banner
call :step 2 "What should come over?"
call :name_note
call :show "  World:     " WORLD_NAME
call :show "  Made from: " SRC_LABEL
echo.
if defined SRC_MOVED (
    echo   %ERR%The game file it was made from has moved:%R%
    call :show "     " SRC_MOVED
    echo   %DIM%Paste its new path for lights / sky dome, or press Enter for terrain only.%R%
    set "_IN="
    set /p "_IN=  %ACC%>%R% "
)
set "SRC_PATH="
if defined SRC_MOVED if defined _IN set "SRC_PATH=%_IN:"=%"
if defined SRC_PATH (
    if /i "%SRC_GAME%"=="tfu360" set "SRC_PARTS=%SRC_PARTS%,lights,flare,dome"
    if /i "%SRC_GAME%"=="tfu2wii" set "SRC_PARTS=%SRC_PARTS%,dome"
    if /i "%SRC_GAME%"=="rc" set "SRC_PARTS=%SRC_PARTS%,lights,flare"
    if /i "%SRC_GAME%"=="lego_cw" set "SRC_PARTS=%SRC_PARTS%,lights,flare"
)
if /i not "%SRC_GAME%"=="unknown" goto :env_other_parts
echo   %DIM%This world was converted before MSHIFY noted its game file. Show MSHIFY the file%R%
echo   %DIM%it was made from to get the game's lights / sky dome - or press Enter to go on without:%R%
echo   %DIM%   TFU / TFU 2 360: the .lp / .lp.wad file, the LevelPacks folder, or the ^<level^>_x360_data folder%R%
echo   %DIM%   TFU 2 Wii: the _wii.lvl     Republic Commando: the .ctm     LEGO: the .gsc%R%
echo.
echo   %KEY%[Enter]%R% go on without     %KEY%B%R% browse for a folder     or paste a file / folder path
set "_IN="
set /p "_IN=  %ACC%>%R% "
if not defined _IN goto :env_other_parts
if /i "%_IN%"=="H" goto :menu
if /i "%_IN%"=="B" (
    call :ask_browse_only _IN "Select the folder with the game file (LevelPacks / _data / Maps)" LAST_LP
)
if not defined _IN goto :env_other_parts
set "LINKSRC=%_IN:"=%"
echo.
%PY% "%SCRIPT%" world-link "%WORLD%" "%LINKSRC%"
if errorlevel 1 (
    call :pause_short
    goto :env_other
)
echo.
pause
goto :env_detect
:env_other_parts
set "PARTS="
set "AUDIODIR="
echo   %DIM%Only what this game / world has is offered. Props are found by their names.%R%
echo.
echo %SRC_PARTS% | find /i "sky" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Sky + fog   (<world>.sky: fog colour / range, far clip)                    [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,sky"
)
echo %SRC_PARTS% | find /i "dome" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Sky dome    (the game's sky models -> world1 dome .msh + <world>.sky)     [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,dome"
)
echo %SRC_PARTS% | find /i "lights" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Lights      (the game's point / spot / sun lights into <world>.LGT)      [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,lights"
)
echo %SRC_PARTS% | find /i "flare" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Effects     (sun flare from the game's sun light, into <world>.fx)     [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,flare"
)
echo %SRC_PARTS% | find /i "destruct" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Destructible (crates, barrels ... -> destructablebuilding)              [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,destruct"
)
echo %SRC_PARTS% | find /i "doors" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Doors       (door props -> SWBF2 doors that slide open when you come near) [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,doors"
)
echo %SRC_PARTS% | find /i "glass" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   DMM glass   (empty the breakable-glass models that show up as shards)   [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,glass"
)
echo %SRC_PARTS% | find /i "turrets" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Turrets     (turret / cannon props -> armedbuilding with weapons)        [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,turrets"
)
echo %SRC_PARTS% | find /i "ships" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Ships       (ships / walkers -> vehicle spawns of stock vehicles)       [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,ships"
)
echo %SRC_PARTS% | find /i "pickups" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Pickups     (health / holocron / Force power props; no collision)       [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,pickups"
)
echo %SRC_PARTS% | find /i "terrain" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Terrain     (a ground just under the lowest floors, .ter switched on)  [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,terrain"
)
echo %SRC_PARTS% | find /i "music" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Music       (a folder of .wav music -> Sound\worlds\<world>)            [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,music"
)
echo %SRC_PARTS% | find /i "retex" >nul
if not errorlevel 1 (
    choice /c YNH /n /m "   Textures from a folder (materials with no texture get <material>_C / _N from loose .dds / .tga) [Y/N]  [H] home "
    if errorlevel 3 goto :menu
    if not errorlevel 2 set "PARTS=%PARTS%,retex"
)
echo   %DIM%Elevators that ride are made from TFU Wii level data only - other ports keep them as props.%R%
echo %PARTS% | find /i "music" >nul
if errorlevel 1 goto :env_other_go
echo.
echo   %DIM%Music: the game's own music is found and picked for this level ^(RC / LEGO .ogg are%R%
echo   %DIM%converted^). Or give any folder of .wav / .ogg ^(win / lose names become the end stings^).%R%
if defined LAST_AUDIO call :show "  Last used:  " LAST_AUDIO
echo   %KEY%[Enter]%R% the game's music     %KEY%B%R% browse     %KEY%L%R% last used     or paste a folder path
set "AUDIODIR="
set "_IN="
set /p "_IN=  %ACC%>%R% "
if not defined _IN goto :env_other_go
if /i "%_IN%"=="H" goto :menu
if /i "%_IN%"=="L" set "AUDIODIR=%LAST_AUDIO%"
if /i "%_IN%"=="B" call :ask_browse_only AUDIODIR "Select the folder with the music" LAST_AUDIO
if /i not "%_IN%"=="L" if /i not "%_IN%"=="B" set "AUDIODIR=%_IN:"=%"
if defined AUDIODIR set "LAST_AUDIO=%AUDIODIR%"
:env_other_go
set "TEXDIRS="
echo %PARTS% | find /i "retex" >nul
if errorlevel 1 goto :env_other_run
if not defined LAST_TEXDIR if exist "%USERPROFILE%\Game Assets\Force Unleashed 2 PC_XBOX\Textures" set "LAST_TEXDIR=%USERPROFILE%\Game Assets\Force Unleashed 2 PC_XBOX\Textures"
echo.
echo   %DIM%The folder with the loose textures ^(subfolders are searched; e.g. ...\Force Unleashed 2 PC_XBOX\Textures^).%R%
if defined LAST_TEXDIR call :show "  Last used:  " LAST_TEXDIR
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder TEXDIRS "Select the folder with the textures" 0 LAST_TEXDIR
if defined GOHOME goto :menu
if defined TEXDIRS set "LAST_TEXDIR=%TEXDIRS%"
:env_other_run
if not defined PARTS goto :menu
call :save_settings
call :banner
call :step 3 "Working"
if defined SRC_PATH (
    %PY% "%SCRIPT%" world-extra "%WORLD%" --parts "%PARTS:~1%" --source "%SRC_PATH%" --audio "%AUDIODIR%" --game "%PICK%" --textures "%TEXDIRS%"
) else (
    %PY% "%SCRIPT%" world-extra "%WORLD%" --parts "%PARTS:~1%" --audio "%AUDIODIR%" --game "%PICK%" --textures "%TEXDIRS%"
)
echo.
pause
goto :menu

rem -------------------------------------------------------- 1. PropData --
:step_props
call :banner
call :step 1 "Where is your Force Unleashed (Wii) PropData folder?"
echo   %DIM%The folder with the chunk .BPK archives, the *_lv3.bni level files%R%
echo   %DIM%and global.model.bni.%R%
echo.
if defined LAST_PROPS call :show "  Last used:  " LAST_PROPS
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder PROPS "Select your Force Unleashed (Wii) PropData folder" 0 LAST_PROPS
if defined GOHOME goto :menu
if not defined PROPS goto :step_props
if not exist "%PROPS%\" (
    echo.
    echo   %ERR%That folder does not exist.%R%
    call :pause_short
    goto :step_props
)
dir /b "%PROPS%\*.bpk" >nul 2>&1 || (
    echo.
    echo   %WRN%No .BPK archives in this folder - models can only come from loose files.%R%
)

rem ----------------------------------------------------------- 2. Levels --
:step_levels
call :banner
call :step 2 "Which levels do you want to convert?"
call :show "  PropData:  " PROPS
echo.
%PY% "%SCRIPT%" list "%PROPS%"
if errorlevel 3 (
    echo.
    echo   %ERR%No level files were found there. Pick the folder that holds the%R%
    echo   %ERR%*_lv3.bni files ^(they sit next to the chunk .BPK archives^).%R%
    call :pause_short
    goto :step_props
)
echo.
echo   %KEY%[Enter]%R% all levels     or numbers / codes, e.g.  %KEY%1,3%R%  or  %KEY%CC%R%
set "LEVELS="
set /p "LEVELS=  %ACC%>%R% "
if /i "%LEVELS%"=="H" goto :menu
if not defined LEVELS set "LEVELS=A"
set "LEVEL_NAMES="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" pick "%PROPS%" "%LEVELS%"`) do set "LEVEL_NAMES=%%L"
%PY% "%SCRIPT%" pick "%PROPS%" "%LEVELS%" >nul
if not errorlevel 1 goto :_okpick1
echo.
call :show "  " LEVEL_NAMES
call :pause_short
goto :step_levels
:_okpick1

rem ----------------------------------------------------------- 3. Output --
:step_out
call :where_to 3
if defined GOHOME goto :menu
if errorlevel 2 goto :step_out
if defined WORLD goto :step_options
call :banner
call :step 3 "Where should everything be saved?"
echo   %DIM%Each level gets its own folder inside it:%R%
echo   %DIM%   ^<LEVEL^>\msh   .msh models + .tga textures%R%
echo   %DIM%   ^<LEVEL^>\odf   one prop .odf per model%R%
echo   %DIM%   ^<LEVEL^>\world1\^<LEVEL^>.wld   every placement from the level files%R%
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the converted levels" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :step_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
if not exist "%OUT%\" (
    echo.
    echo   %ERR%That folder could not be created.%R%
    call :pause_short
    goto :step_out
)

rem ---------------------------------------------------------- 4. Options --
:step_options
call :banner
call :step 4 "Options"
echo.
choice /c YNH /n /m "   Add a hidden collision_ copy to every msh (like MSH Prepare)?   [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "COLL=1"
if errorlevel 2 set "COLL=0"
choice /c YNH /n /m "   Make _lod2 (55%%) and _lod3 (33%%) copies (like MSH Prepare)?    [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "LODS=1"
if errorlevel 2 set "LODS=0"
echo.
echo   %DIM%Shadow volumes (sv_) only work on closed meshes; most game props are open.%R%
choice /c CANH /n /m "   Shadow volumes:  [C] closed meshes only   [A] all meshes   [N] none  [H] home "
if errorlevel 4 goto :menu
set "SHADOWS=closed"
if errorlevel 2 set "SHADOWS=all"
if errorlevel 3 set "SHADOWS=none"
choice /c YNH /n /m "   Use the game's normal maps (SWBF2 Normalmapped materials)?      [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "NMAPS=1"
if errorlevel 2 set "NMAPS=0"
echo.
choice /c YNH /n /m "   Include the level geometry (the chunks' *_Viz_* meshes)?       [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "GEO=1"
if errorlevel 2 set "GEO=0"
choice /c YNH /n /m "   Keep the game's vertex colours (baked lighting)?               [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "COLS=1"
if errorlevel 2 set "COLS=0"
echo.
echo   %DIM%Scale: game units are centimetres, SWBF uses metres ^(0.01 = the game's own size^).%R%
call :ask_scale tfuwii 0.01 0.01 ""
if /i "%SCALE%"=="H" goto :menu
echo.
echo   %DIM%TFU Wii levels come out mirrored. Default: mirror X, Y and Z, then turn 180 around X%R%
echo   %DIM%so it is the right way up again ^(= mirrored left/right^).%R%
choice /c YNCH /n /m "   Fix the mirroring?  [Y] yes, X Y Z + turn upright   [N] keep as stored   [C] custom  [H] home "
if errorlevel 4 goto :menu
set "MIRROR=xyz"
set "ROTATE=x:180"
if errorlevel 3 goto :tfu_custom_mirror
if errorlevel 2 (
    set "MIRROR=none"
    set "ROTATE=none"
)
goto :step_confirm
:tfu_custom_mirror
set "MIRROR="
set /p "MIRROR=   Mirror axes %DIM%(any of x y z, e.g. xyz or x; Enter = none)%R% %ACC%>%R% "
if /i "%MIRROR%"=="H" goto :menu
if not defined MIRROR set "MIRROR=none"
set "ROTATE="
set /p "ROTATE=   Then turn %DIM%(axis:degrees, e.g. x:180 or y:-90; Enter = none)%R% %ACC%>%R% "
if /i "%ROTATE%"=="H" goto :menu
if not defined ROTATE set "ROTATE=none"

rem ---------------------------------------------------------- 5. Confirm --
:step_confirm
call :banner
call :step 5 "Ready to convert"
call :name_note
call :show "   Levels:     " LEVEL_NAMES
call :show "   PropData:   " PROPS
if defined WORLD (call :show "   Into world: " WORLD_NAME) else (call :show "   Save to:    " OUT)
if "%MERGE%"=="wld" echo    Placements: %KEY%merged into the world's .wld%R%
if "%MERGE%"=="layer" echo    Placements: %KEY%a new layer of the world%R%
call :yesno COLL  "   Collision:  "
call :yesno LODS  "   LODs:       "
echo    Shadows:    %KEY%%SHADOWS%%R%
call :yesno NMAPS "   Normal maps:"
call :yesno GEO   "   Geometry:   "
call :yesno COLS  "   Colours:    "
echo    Scale:      %KEY%%SCALE%%R%
echo    Mirror:     %KEY%%MIRROR%%R%   turn: %KEY%%ROTATE%%R%
echo.
choice /c YNBH /n /m "   Start?  [Y] yes   [N] quit   [B] back to the start  [H] home "
if errorlevel 4 goto :menu
if errorlevel 3 goto :menu
if errorlevel 2 goto :quit

call :save_settings

rem ---------------------------------------------------------------- 6. Run --
call :banner
call :step 6 "Converting"
if defined WORLD (
    %PY% "%SCRIPT%" convert "%PROPS%" "%OUT%" --levels "%LEVELS%" --world "%WORLD%" --merge %MERGE% --mirror "%MIRROR%" --rotate "%ROTATE%" --scale %SCALE% --collision %COLL% --lods %LODS% --shadows %SHADOWS% --normalmaps %NMAPS% --geometry %GEO% --colors %COLS%
) else (
    %PY% "%SCRIPT%" convert "%PROPS%" "%OUT%" --levels "%LEVELS%" --mirror "%MIRROR%" --rotate "%ROTATE%" --scale %SCALE% --collision %COLL% --lods %LODS% --shadows %SHADOWS% --normalmaps %NMAPS% --geometry %GEO% --colors %COLS%
)
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo   %ERR%The converter stopped with an error ^(code %RC%^). See the messages above.%R%
) else (
    echo   %OK%All done.%R%  %DIM%Copy the msh and odf folders into your world folder, e.g.%R%
    echo   %DIM%C:\BF2_ModTools\data_ABC\Worlds\ABC\msh and \odf, and open world1\^<LEVEL^>.wld.%R%
)
echo.
if "%RC%"=="0" call :offer_beautify
if defined GOHOME goto :menu
choice /c YNH /n /m "   Open the output folder?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 start "" explorer "%OUT%"
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit


rem ==========================================================================
rem  2  Model / level files (FBX, glTF, GLB, OBJ, GTO)
rem ==========================================================================
:scene_in
call :banner
call :step 1 "Where are the model / level files?"
echo   %DIM%A folder (searched with its subfolders) or one file:%R%
echo   %DIM%.fbx  .gltf  .glb  .obj  .gto  .blend ^(needs Blender^)  manifest.json ^(TFU360 exporter data^)  TFU2 Wii *_wii.lvl  .gsc  .ctm  res_*.pak%R%
echo   %DIM%Jedi Outcast / Academy: .bsp, or the .pk3 / .zip / .rar / .7z it came in%R%
if defined GAMEHINT echo   %ACC%%GAMEHINT%%R%
echo.
if defined LAST_SCENE call :show "  Last used:  " LAST_SCENE
echo.
echo   %KEY%[Enter]%R% browse for a folder     %KEY%L%R% last used     or paste a folder / file path
call :ask_folder SCENE "Select the folder with your FBX / glTF / OBJ / GTO files" 0 LAST_SCENE
if defined GOHOME goto :menu
if not defined SCENE goto :scene_in
if not exist "%SCENE%" (
    echo.
    echo   %ERR%That folder or file does not exist.%R%
    call :pause_short
    goto :scene_in
)

:scene_files
call :banner
call :step 2 "Which files?"
call :show "  From:  " SCENE
echo.
%PY% "%SCRIPT%" scan "%SCENE%"
if errorlevel 3 (
    echo.
    echo   %ERR%No .fbx, .gltf, .glb, .obj or .gto files were found there.%R%
    call :pause_short
    goto :scene_in
)
echo.
echo   %KEY%[Enter]%R% all files     or numbers, e.g.  %KEY%1,3%R%  or  %KEY%2-9%R%
set "FILES="
set /p "FILES=  %ACC%>%R% "
if /i "%FILES%"=="H" goto :menu
if not defined FILES set "FILES=A"
set "FILE_COUNT="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" scene-pick "%SCENE%" "%FILES%"`) do set "FILE_COUNT=%%L"
%PY% "%SCRIPT%" scene-pick "%SCENE%" "%FILES%" >nul
if not errorlevel 1 goto :_okpick2
echo.
call :show "  " FILE_COUNT
call :pause_short
goto :scene_files
:_okpick2

:scene_mode
call :banner
call :step 3 "What are they?"
echo     %KEY%L%R%  Levels / scenes  %DIM%- one world per file: each mesh object becomes a prop%R%
echo        %DIM%placed in world1\^<file^>.wld; repeated meshes share one msh%R%
echo.
echo     %KEY%M%R%  Single models   %DIM%- one msh per file, all of its parts merged%R%
echo.
choice /c LMH /n /m "   Choose [L/M]  [H] home "
if errorlevel 3 goto :menu
set "MODE=level"
if errorlevel 2 set "MODE=model"

:scene_out
if "%MODE%"=="level" (
    call :where_to 4
    if defined GOHOME goto :menu
    if errorlevel 2 goto :scene_out
)
if defined WORLD goto :scene_options
call :banner
call :step 4 "Where should everything be saved?"
if "%MODE%"=="level" (
    echo   %DIM%Each file gets its own folder inside it:%R%
    echo   %DIM%   ^<file^>\msh   .msh models + .tga textures%R%
    echo   %DIM%   ^<file^>\odf   one prop .odf per model%R%
    echo   %DIM%   ^<file^>\world1\^<file^>.wld   every placement%R%
) else (
    echo   %DIM%   msh\   one .msh per file + .tga textures%R%
    echo   %DIM%   odf\   one prop .odf per msh%R%
)
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the converted files" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :scene_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
if not exist "%OUT%\" (
    echo.
    echo   %ERR%That folder could not be created.%R%
    call :pause_short
    goto :scene_out
)

:scene_options
call :banner
call :step 5 "Options"
echo.
choice /c YNH /n /m "   Add a hidden collision_ copy to every msh (like MSH Prepare)?   [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "COLL=1"
if errorlevel 2 set "COLL=0"
choice /c YNH /n /m "   Make _lod2 (55%%) and _lod3 (33%%) copies (like MSH Prepare)?    [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "LODS=1"
if errorlevel 2 set "LODS=0"
echo.
echo   %DIM%Shadow volumes (sv_) only work on closed meshes.%R%
choice /c CANH /n /m "   Shadow volumes:  [C] closed meshes only   [A] all meshes   [N] none  [H] home "
if errorlevel 4 goto :menu
set "SHADOWS=closed"
if errorlevel 2 set "SHADOWS=all"
if errorlevel 3 set "SHADOWS=none"
choice /c YNH /n /m "   Use normal maps (SWBF2 Normalmapped materials)?                [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "NMAPS=1"
if errorlevel 2 set "NMAPS=0"
choice /c YNH /n /m "   Keep vertex colours?                                           [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "COLS=1"
if errorlevel 2 set "COLS=0"
echo.
echo   %DIM%Up axis: Auto reads it from the file (FBX settings; glTF and OBJ are Y up).%R%
choice /c AYZH /n /m "   Up axis:  [A] auto   [Y] Y up   [Z] Z up  [H] home "
if errorlevel 4 goto :menu
set "UP=auto"
if errorlevel 2 set "UP=y"
if errorlevel 3 set "UP=z"
echo.
echo   %DIM%Scale: units are read from the file; 1 keeps them as they are.%R%
call :ask_scale "%GAMEID%" 1 1 "%SCENE%"
if /i "%SCALE%"=="H" goto :menu
echo.
echo   %DIM%Textures are looked for next to the files and in their subfolders.%R%
echo   %DIM%Another folder to search?%R%  %KEY%[Enter]%R% none     %KEY%B%R% browse     %KEY%L%R% last used     or paste a path
set "TEXDIR="
set "_IN="
set /p "_IN=  %ACC%>%R% "
if defined _IN set "_IN=%_IN:"=%"
if not defined _IN goto :scene_tex_done
if /i "%_IN%"=="B" (
    call :ask_browse_only TEXDIR "Select an extra texture folder" LAST_TEX
    goto :scene_tex_done
)
if /i "%_IN%"=="H" (
    set "GOHOME=1"
    exit /b
)
if /i "%_IN%"=="L" (
    set "TEXDIR=%LAST_TEX%"
    goto :scene_tex_done
)
set "TEXDIR=%_IN%"
:scene_tex_done
if not defined TEXDIR goto :scene_confirm
if "%TEXDIR:~-1%"=="\" set "TEXDIR=%TEXDIR%."

:scene_confirm
call :banner
call :step 6 "Ready to convert"
call :name_note
call :show "   Files:      " FILE_COUNT
call :show "   From:       " SCENE
if defined WORLD (call :show "   Into world: " WORLD_NAME) else (call :show "   Save to:    " OUT)
if "%MERGE%"=="wld" echo    Placements: %KEY%merged into the world's .wld%R%
if "%MERGE%"=="layer" echo    Placements: %KEY%a new layer of the world%R%
if "%MODE%"=="level" (echo    Mode:       %KEY%one world per file%R%) else (echo    Mode:       %KEY%one msh per file%R%)
call :yesno COLL  "   Collision:  "
call :yesno LODS  "   LODs:       "
echo    Shadows:    %KEY%%SHADOWS%%R%
call :yesno NMAPS "   Normal maps:"
call :yesno COLS  "   Colours:    "
echo    Up axis:    %KEY%%UP%%R%
echo    Scale:      %KEY%%SCALE%%R%
if defined TEXDIR call :show "   Textures:   " TEXDIR
echo.
choice /c YNBH /n /m "   Start?  [Y] yes   [N] quit   [B] back to the start  [H] home "
if errorlevel 4 goto :menu
if errorlevel 3 goto :menu
if errorlevel 2 goto :quit

call :save_settings

call :banner
call :step 7 "Converting"
if defined WORLD (
    %PY% "%SCRIPT%" scene "%SCENE%" "%OUT%" --files "%FILES%" --mode %MODE% --world "%WORLD%" --merge %MERGE% --up %UP% --scale %SCALE% --textures "%TEXDIR%" --collision %COLL% --lods %LODS% --shadows %SHADOWS% --normalmaps %NMAPS% --colors %COLS%
) else (
    %PY% "%SCRIPT%" scene "%SCENE%" "%OUT%" --files "%FILES%" --mode %MODE% --up %UP% --scale %SCALE% --textures "%TEXDIR%" --collision %COLL% --lods %LODS% --shadows %SHADOWS% --normalmaps %NMAPS% --colors %COLS%
)
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo   %ERR%The converter stopped with an error ^(code %RC%^). See the messages above.%R%
) else (
    echo   %OK%All done.%R%  %DIM%Copy the msh and odf folders into your world folder, e.g.%R%
    echo   %DIM%C:\BF2_ModTools\data_ABC\Worlds\ABC\msh and \odf.%R%
)
echo.
if "%RC%"=="0" call :offer_beautify
if defined GOHOME goto :menu
choice /c YNH /n /m "   Open the output folder?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 start "" explorer "%OUT%"
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit


rem ==========================================================================
rem  3  Characters (rigged models)
rem ==========================================================================
:char_in
call :banner
call :step 1 "Where are the character models?"
echo   %DIM%A folder (searched with its subfolders) or one file. Rigged models are%R%
echo   %DIM%found automatically: TFU Wii .mdl/.mdg with a skeleton (bone names come%R%
echo   %DIM%from a matching .anm in the same folder), FBX or glTF with an armature.%R%
echo.
if defined LAST_SCENE call :show "  Last used:  " LAST_SCENE
echo.
echo   %KEY%[Enter]%R% browse for a folder     %KEY%L%R% last used     or paste a folder / file path
call :ask_folder SCENE "Select the folder with your character models" 0 LAST_SCENE
if defined GOHOME goto :menu
if not defined SCENE goto :char_in
if not exist "%SCENE%" (
    echo.
    echo   %ERR%That folder or file does not exist.%R%
    call :pause_short
    goto :char_in
)

:char_files
call :banner
call :step 2 "Which characters?"
call :show "  From:  " SCENE
echo.
%PY% "%SCRIPT%" chars-scan "%SCENE%"
if errorlevel 3 (
    echo.
    echo   %ERR%No rigged models were found there.%R%
    call :pause_short
    goto :char_in
)
echo.
echo   %KEY%[Enter]%R% all     or numbers, e.g.  %KEY%1,3%R%  or  %KEY%2-9%R%
set "FILES="
set /p "FILES=  %ACC%>%R% "
if /i "%FILES%"=="H" goto :menu
if not defined FILES set "FILES=A"
set "FILE_COUNT="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" chars-pick "%SCENE%" "%FILES%"`) do set "FILE_COUNT=%%L"
%PY% "%SCRIPT%" chars-pick "%SCENE%" "%FILES%" >nul
if not errorlevel 1 goto :_okpick3
echo.
call :show "  " FILE_COUNT
call :pause_short
goto :char_files
:_okpick3

:char_out
call :banner
call :step 3 "Where should everything be saved?"
echo   %DIM%   msh\   one rigged .msh per character + .tga textures%R%
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder OUT "Choose where to save the characters" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined OUT goto :char_out
if not exist "%OUT%\" mkdir "%OUT%" 2>nul
if not exist "%OUT%\" (
    echo.
    echo   %ERR%That folder could not be created.%R%
    call :pause_short
    goto :char_out
)

:char_options
call :banner
call :step 4 "Options"
echo.
choice /c YNH /n /m "   Use normal maps (SWBF2 Normalmapped materials)?                [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "NMAPS=1"
if errorlevel 2 set "NMAPS=0"
choice /c YNH /n /m "   Keep vertex colours?                                           [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "COLS=1"
if errorlevel 2 set "COLS=0"
echo.
echo   %DIM%FBX / glTF only:%R%
choice /c AYZH /n /m "   Up axis:  [A] auto   [Y] Y up   [Z] Z up  [H] home "
if errorlevel 4 goto :menu
set "UP=auto"
if errorlevel 2 set "UP=y"
if errorlevel 3 set "UP=z"
set "SCALE="
set /p "SCALE=   Scale %DIM%[Enter = 1, units are read from the file]%R% %ACC%>%R% "
if /i "%SCALE%"=="H" goto :menu
if not defined SCALE set "SCALE=1"
echo.
echo   %DIM%Another texture folder to search?%R%  %KEY%[Enter]%R% none     %KEY%B%R% browse     %KEY%L%R% last used     or paste a path
set "TEXDIR="
set "_IN="
set /p "_IN=  %ACC%>%R% "
if defined _IN set "_IN=%_IN:"=%"
if not defined _IN goto :char_tex_done
if /i "%_IN%"=="B" (
    call :ask_browse_only TEXDIR "Select an extra texture folder" LAST_TEX
    goto :char_tex_done
)
if /i "%_IN%"=="L" (
    set "TEXDIR=%LAST_TEX%"
    goto :char_tex_done
)
set "TEXDIR=%_IN%"
:char_tex_done
if not defined TEXDIR goto :char_confirm
if "%TEXDIR:~-1%"=="\" set "TEXDIR=%TEXDIR%."

:char_confirm
call :banner
call :step 5 "Ready to convert"
call :show "   Characters: " FILE_COUNT
call :show "   From:       " SCENE
call :show "   Save to:    " OUT
call :yesno NMAPS "   Normal maps:"
call :yesno COLS  "   Colours:    "
echo    Up axis:    %KEY%%UP%%R%
echo    Scale:      %KEY%%SCALE%%R%
if defined TEXDIR call :show "   Textures:   " TEXDIR
echo.
choice /c YNBH /n /m "   Start?  [Y] yes   [N] quit   [B] back to the start  [H] home "
if errorlevel 4 goto :menu
if errorlevel 3 goto :menu
if errorlevel 2 goto :quit

call :save_settings

call :banner
call :step 6 "Converting"
%PY% "%SCRIPT%" chars "%SCENE%" "%OUT%" --files "%FILES%" --up %UP% --scale %SCALE% --textures "%TEXDIR%" --normalmaps %NMAPS% --colors %COLS%
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo   %ERR%The converter stopped with an error ^(code %RC%^). See the messages above.%R%
) else (
    echo   %OK%All done.%R%  %DIM%Each msh keeps the game's skeleton and skin weights.%R%
)
echo.
if "%RC%"=="0" call :offer_beautify
if defined GOHOME goto :menu
choice /c YNH /n /m "   Open the output folder?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 start "" explorer "%OUT%"
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit



rem ==========================================================================
rem  4  Beautify .msh files
rem ==========================================================================
:beaut_in
call :trace "4: pick folder"
call :banner
call :step 1 "Which .msh files do you want to beautify?"
echo   %DIM%A folder (searched with its subfolders) or one .msh file.%R%
echo   %DIM%Textures are looked for next to each .msh and in its PC \ msh subfolders.%R%
echo.
if defined LAST_BEAUT call :show "  Last used:  " LAST_BEAUT
echo.
echo   %KEY%[Enter]%R% browse for a folder     %KEY%L%R% last used     or paste a folder / file path
call :ask_folder BEAUT "Select the folder with your .msh files" 0 LAST_BEAUT
if defined GOHOME goto :menu
if not defined BEAUT goto :beaut_in
if not exist "%BEAUT%" (
    echo.
    echo   %ERR%That folder or file does not exist.%R%
    call :pause_short
    goto :beaut_in
)

:beaut_files
call :trace "4: scan"
call :banner
call :step 2 "Which files?"
call :show "  From:  " BEAUT
echo.
%PY% "%SCRIPT%" beautify-scan "%BEAUT%"
if errorlevel 9 goto :beaut_crash
if errorlevel 3 (
    echo.
    echo   %ERR%No .msh files were found there.%R%
    call :pause_short
    goto :beaut_in
)
echo.
echo   %KEY%[Enter]%R% all files     or numbers, e.g.  %KEY%1,3%R%  or  %KEY%2-9%R%
set "FILES="
set /p "FILES=  %ACC%>%R% "
if not defined FILES set "FILES=A"
set "FILES=%FILES:"=%"
if not defined FILES set "FILES=A"
if /i "%FILES%"=="H" goto :menu
rem  a folder / file path typed here instead of numbers: use it as the new source
if not "%FILES:\=%"=="%FILES%" goto :beaut_files_path
call :trace "4: pick files"
set "FILE_COUNT="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" beautify-pick "%BEAUT%" "%FILES%"`) do set "FILE_COUNT=%%L"
%PY% "%SCRIPT%" beautify-pick "%BEAUT%" "%FILES%" >nul
if errorlevel 9 goto :beaut_crash
if not errorlevel 1 goto :beaut_out
rem  shown with :show - the text can hold brackets, e.g. "file(s)", which break a ( ) block
echo.
call :show "  " FILE_COUNT
call :pause_short
goto :beaut_files
:beaut_files_path
set "BEAUT=%FILES%"
if exist "%BEAUT%" goto :beaut_files
goto :beaut_in

:beaut_out
call :trace "4: output"
call :banner
call :step 3 "Where should the beautified files go?"
echo     %KEY%B%R%  a %KEY%beautified%R% folder next to each .msh  %DIM%(originals untouched)%R%
echo     %KEY%O%R%  overwrite the originals  %DIM%(a copy goes to _msh_backup first)%R%
echo     %KEY%F%R%  one folder of my choice
echo.
choice /c BOFH /n /m "   Choose [B/O/F]  [H] home "
if errorlevel 4 goto :menu
set "BOUT="
set "BWHERE=--recursive 1"
set "BWHERE_TXT=beautified folder next to each .msh"
if errorlevel 3 goto :beaut_pick_out
if errorlevel 2 (
    set "BWHERE=--recursive 1 --overwrite"
    set "BWHERE_TXT=over the originals, backup in _msh_backup"
)
goto :beaut_options
:beaut_pick_out
echo.
if defined LAST_OUT call :show "  Last used:  " LAST_OUT
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder BOUT "Choose where to save the beautified .msh files" 1 LAST_OUT
if defined GOHOME goto :menu
if not defined BOUT goto :beaut_out
if not exist "%BOUT%\" mkdir "%BOUT%" 2>nul
set "OUT=%BOUT%"
set "BWHERE_TXT=%BOUT%"

:beaut_options
call :trace "4: options"
call :banner
call :step 4 "Options"
echo.
choice /c PXSUH /n /m "   Platform:  [P] PC   [X] Xbox   [S] PS2   [U] PSP  [H] home "
if errorlevel 5 goto :menu
set "PLAT=PC"
if errorlevel 2 set "PLAT=XBOX"
if errorlevel 3 set "PLAT=PS2"
if errorlevel 4 set "PLAT=PSP"
echo.
echo   %DIM%Props only - units, skinned models and held weapons keep their geometry.%R%
echo   %DIM%Files that already have them are left as they are.%R%
choice /c YNH /n /m "   Add hidden collision_ copies?                                  [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "COLL=1"
if errorlevel 2 set "COLL=0"
choice /c YNH /n /m "   Add sv_ shadow volume copies?                                  [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "SHADOWS=all"
if errorlevel 2 set "SHADOWS=none"
choice /c YNH /n /m "   Make _lod2 (55%%) and _lod3 (33%%) copies?                        [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "LODS=1"
if errorlevel 2 set "LODS=0"
echo.
choice /c YNH /n /m "   Write textures (.png/.dds to .tga, spec map into the alpha)?   [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "BTEX=1"
if errorlevel 2 set "BTEX=0"
choice /c YNH /n /m "   Make red / green / blue mask vertex colours white?             [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "BCOLS="
if errorlevel 2 set "BCOLS=--keep-colors"
echo.
echo   %DIM%Anything else that should glow? .msh, material or texture names, comma separated%R%
echo   %DIM%e.g.  p0923_cc_neonsign, CC_069     ^(Enter = none^)%R%
set "BGLOW="
set /p "BGLOW=  %ACC%>%R% "
if defined BGLOW set "BGLOW=%BGLOW:"=%"
call :trace "4: pillow check"
call :need_pillow
if defined GOHOME goto :menu

:beaut_confirm
call :trace "4: confirm"
call :banner
call :step 5 "Ready to beautify"
call :show "   Files:      " FILE_COUNT
call :show "   From:       " BEAUT
call :show "   Save to:    " BWHERE_TXT
echo    Platform:   %KEY%%PLAT%%R%
call :yesno COLL  "   Collision:  "
if "%SHADOWS%"=="all" (echo    Shadows:    %OK%yes%R%) else (echo    Shadows:    %DIM%no%R%)
call :yesno LODS  "   LODs:       "
call :yesno BTEX  "   Textures:   "
if defined BCOLS (echo    Mask colours: %DIM%kept%R%) else (echo    Mask colours: %OK%made white%R%)
echo.
choice /c YNBH /n /m "   Start?  [Y] yes   [N] quit   [B] back to the start  [H] home "
if errorlevel 4 goto :menu
if errorlevel 3 goto :menu
if errorlevel 2 goto :quit

call :save_settings

call :trace "4: beautify"
call :banner
call :step 6 "Beautifying"
if defined BOUT (
    %PY% "%SCRIPT%" beautify "%BEAUT%" --files "%FILES%" --recursive 1 --out "%BOUT%" --platform %PLAT% --collision %COLL% --shadows %SHADOWS% --lods %LODS% --textures %BTEX% %BCOLS% --glow "%BGLOW%"
) else (
    %PY% "%SCRIPT%" beautify "%BEAUT%" --files "%FILES%" %BWHERE% --platform %PLAT% --collision %COLL% --shadows %SHADOWS% --lods %LODS% --textures %BTEX% %BCOLS% --glow "%BGLOW%"
)
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="9" goto :beaut_crash
if not "%RC%"=="0" (
    echo   %ERR%Some files could not be beautified ^(code %RC%^). See the messages above.%R%
) else (
    echo   %OK%All done.%R%  %DIM%A report is in MSHIFY_beautify_log.txt.%R%
)
echo.
set "_OPEN=%BOUT%"
if not defined _OPEN set "_OPEN=%BEAUT%"
choice /c YNH /n /m "   Open the folder?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 start "" explorer "%_OPEN%"
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit


:where_to
rem  %1 = step number. Sets WORLD / WORLD_NAME / MERGE / OUT for an existing world, or clears WORLD.
rem  errorlevel 2 = try again
set "WORLD="
set "MERGE="
call :banner
call :step %~1 "Where should the result go?"
echo     %KEY%N%R%  a new folder  %DIM%- msh\, odf\ and world1\^<name^>.wld (open it on its own)%R%
echo.
echo     %KEY%W%R%  into an existing BF2 world: %KEY%merge the props into its .wld%R%
echo        %DIM%msh / odf go into its msh and odf folders; running it again replaces%R%
echo        %DIM%the props it added before, your own objects stay%R%
echo.
echo     %KEY%L%R%  into an existing BF2 world: %KEY%as a new layer%R%
echo        %DIM%^<world^>_^<name^>.lyr, added to the .ldx and the world .req; hide or%R%
echo        %DIM%delete the whole layer in ZeroEditor%R%
echo.
choice /c NWLH /n /m "   Choose [N/W/L]  [H] home "
if errorlevel 4 (set "GOHOME=1" & exit /b 9)
if errorlevel 3 (set "MERGE=layer") else if errorlevel 2 (set "MERGE=wld") else (exit /b 0)
echo.
echo   %DIM%The world folder, e.g. C:\BF2_ModTools\data_ABC\Worlds\ABC (or its .wld).%R%
if defined LAST_WORLD call :show "  Last used:  " LAST_WORLD
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder WORLD "Select the BF2 world folder (Worlds\ABC)" 0 LAST_WORLD
if defined GOHOME exit /b 9
if not defined WORLD exit /b 2
set "WORLD_NAME="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" world-check "%WORLD%"`) do set "WORLD_NAME=%%L"
%PY% "%SCRIPT%" world-check "%WORLD%" >nul
if errorlevel 1 (
    echo.
    echo   %ERR%No .wld file was found there - pick the world folder ^(Worlds\ABC^).%R%
    set "WORLD="
    call :pause_short
    exit /b 2
)
set "OUT=%WORLD%"
exit /b 0

:offer_beautify
rem  after a conversion: beautify the new msh files in place (materials, textures, incans)
echo.
choice /c YNH /n /m "   Beautify the new .msh files too (materials, normal / spec maps, incans)?  [Y/N]  [H] home "
if errorlevel 3 (set "GOHOME=1" & exit /b 9)
if errorlevel 2 exit /b
call :need_pillow
if defined GOHOME goto :menu
echo.
%PY% "%SCRIPT%" beautify "%OUT%" --recursive 1 --overwrite --no-backup --steps cleanup,materials,incans
echo.
exit /b

:trace
rem  breadcrumb for crash reports: MSHIFY_trace.txt shows the last step that was reached
>> "%~dp0MSHIFY_trace.txt" echo %date% %time%  %~1
exit /b

:beaut_crash
echo.
echo   %ERR%Beautify stopped with an error - the details are above.%R%
echo   %DIM%A copy was saved to MSHIFY_crash_log.txt next to MSHIFY.bat.%R%
echo.
pause
goto :menu

:need_pillow
%PY% -c "import PIL, numpy" >nul 2>&1 && exit /b
echo.
echo   %WRN%Pillow and numpy are needed for textures, colour checks and LODs.%R%
choice /c YNH /n /m "   Install them now (pip install pillow numpy)?  [Y/N]  [H] home "
if errorlevel 3 (set "GOHOME=1" & exit /b 9)
if errorlevel 2 exit /b
%PY% -m pip install --user pillow numpy
exit /b


rem ==========================================================================
rem  5  MSH editor
rem ==========================================================================
:editor
set "EDITOR=%~dp0mshify_editor.html"
if not exist "%EDITOR%" (
    echo   %ERR%mshify_editor.html was not found next to this .bat file.%R%
    call :pause_short
    goto :menu
)
echo.
echo   %DIM%Opening the editor in Microsoft Edge ^(Chrome works too: drag the file onto it^).%R%
echo   %DIM%Use "Open folder" so it finds the textures and can save straight back to the .msh.%R%
start "" msedge "%EDITOR%" 2>nul || start "" "%EDITOR%"
call :pause_short
goto :menu


rem ==========================================================================
rem  6  Scale a whole world
rem ==========================================================================
:scale_in
call :banner
call :step 1 "Which world?"
echo   %DIM%The world folder, e.g. C:\BF2_ModTools\data_CC0\Worlds\CT2 - every .msh in its msh folder%R%
echo   %DIM%is scaled about the world origin, and every object moves with the level so it keeps its%R%
echo   %DIM%place relative to the buildings ^(stock models move but keep their size^). Control zones%R%
echo   %DIM%stay where you put them.%R%
echo   %DIM%Originals go to C:\BF2_ModTools\_mshify_backups ^(outside the data folder^).%R%
echo.
if defined LAST_WORLD call :show "  Last used:  " LAST_WORLD
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder WORLD "Select the BF2 world folder (Worlds\ABC)" 0 LAST_WORLD
if defined GOHOME goto :menu
if not defined WORLD goto :menu
set "WORLD_NAME="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" world-check "%WORLD%"`) do set "WORLD_NAME=%%L"
%PY% "%SCRIPT%" world-check "%WORLD%" >nul
if errorlevel 1 (
    echo.
    echo   %ERR%No .wld file was found there.%R%
    call :pause_short
    goto :scale_in
)
call :banner
call :step 2 "How much bigger?"
call :show "  World:  " WORLD_NAME
echo.
echo   %DIM%Now:%R%
del "%TEMP%\mshify_scale_rec.txt" 2>nul
%PY% "%SCRIPT%" scale-info "%WORLD%" --out "%TEMP%\mshify_scale_rec.txt"
echo.
echo   %DIM%1.25 = a quarter bigger, 1.5 = half again, 2 = double, 0.8 = smaller.%R%
call :ask_factor
if /i "%FACTOR%"=="H" goto :menu
if not defined FACTOR goto :scale_in
echo.
choice /c BMPH /n /m "   Scale  [B] models and placements   [M] models only   [P] placements only  [H] home "
if errorlevel 4 goto :menu
set "SCOPE="
if errorlevel 3 (set "SCOPE=--placements-only") else if errorlevel 2 (set "SCOPE=--models-only")
echo.
choice /c YNH /n /m "   Start?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if errorlevel 2 goto :menu
call :save_settings
echo.
%PY% "%SCRIPT%" scale-world "%WORLD%" %FACTOR% %SCOPE%
echo.
echo   %DIM%Running it again scales again - the originals stay in _mshify_backups.%R%
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit


rem ==========================================================================
rem  8  Edit an existing world: pick the game port, then sky / dome / lights / props
rem ==========================================================================
:env_in
call :banner
call :step 1 "Which world?"
echo   %DIM%A world MSHIFY made, e.g. C:\BF2_ModTools\data_CC0\Worlds\CT2 - the game it came from is detected.%R%
echo.
if defined LAST_WORLD call :show "  Last used:  " LAST_WORLD
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder WORLD "Select the BF2 world folder (Worlds\ABC)" 0 LAST_WORLD
if defined GOHOME goto :menu
if not defined WORLD goto :menu
set "WORLD_NAME="
for /f "usebackq delims=" %%L in (`%PY% "%SCRIPT%" world-check "%WORLD%"`) do set "WORLD_NAME=%%L"
%PY% "%SCRIPT%" world-check "%WORLD%" >nul
if errorlevel 1 (
    echo.
    echo   %ERR%No .wld file was found there.%R%
    call :pause_short
    goto :env_in
)
set "SRC_GAME="
set "SRC_LABEL="
set "SRC_PARTS="
set "SRC_MOVED="
:env_detect
set "SRC_GAME="
set "SRC_LABEL="
set "SRC_PARTS="
set "SRC_MOVED="
for /f "usebackq tokens=1,2,3 delims=|" %%A in (`%PY% "%SCRIPT%" world-game "%WORLD%" --search "%LAST_OUT%;%LAST_LP%;%LAST_LP2%;%LAST_SCENE%;%WORLD%\.."`) do (
    if /i "%%A"=="moved" (set "SRC_MOVED=%%B") else (
        set "SRC_GAME=%%A"
        set "SRC_LABEL=%%B"
        set "SRC_PARTS=%%C"
    )
)
set "DET_GAME=%SRC_GAME%"
set "DET_LABEL=%SRC_LABEL%"
:env_pick
call :banner
call :step 2 "Which game port is this world from?"
call :name_note
call :show "  World:     " WORLD_NAME
if defined DET_LABEL call :show "  Detected:  " DET_LABEL
echo.
echo   %DIM%Sky, dome, lights, effects, music, terrain, doors, destructibles, turrets, ships,%R%
echo   %DIM%elevators and pickups are loaded from that game's own files.%R%
echo.
echo   %KEY%1%R% Force Unleashed (Wii)            %KEY%6%R% Republic Commando
echo   %KEY%2%R% Force Unleashed (Xbox 360)       %KEY%7%R% Revenge of the Sith
echo   %KEY%3%R% Force Unleashed (PC)             %KEY%8%R% LEGO Star Wars TCS
echo   %KEY%4%R% Force Unleashed II (Xbox 360)    %KEY%9%R% LEGO Star Wars III Clone Wars
echo   %KEY%5%R% Force Unleashed II (Wii)
echo.
echo   %KEY%[Enter]%R% the detected one     %KEY%H%R% home
set "PICK="
set "_IN="
set /p "_IN=  %ACC%>%R% "
if /i "%_IN%"=="H" goto :menu
if "%_IN%"=="1" set "PICK=tfuwii"
if "%_IN%"=="2" set "PICK=tfu360"
if "%_IN%"=="3" set "PICK=gto"
if "%_IN%"=="4" set "PICK=tfu2_360"
if "%_IN%"=="5" set "PICK=tfu2wii"
if "%_IN%"=="6" set "PICK=rc"
if "%_IN%"=="7" set "PICK=rots"
if "%_IN%"=="8" set "PICK=lego_tcs"
if "%_IN%"=="9" set "PICK=lego_cw"
if defined _IN if not defined PICK goto :env_pick
if not defined PICK set "PICK=%DET_GAME%"
if /i "%PICK%"=="unknown" set "PICK="
if /i "%PICK%"=="tfuwii" goto :env_props
if not defined PICK goto :env_other
:env_redetect
set "SRC_GAME="
set "SRC_LABEL="
set "SRC_PARTS="
set "SRC_MOVED="
set "SRC_NEED="
for /f "usebackq tokens=1,2,3 delims=|" %%A in (`%PY% "%SCRIPT%" world-game "%WORLD%" --game %PICK% --search "%LAST_OUT%;%LAST_LP%;%LAST_LP2%;%LAST_SCENE%;%WORLD%\.."`) do (
    if /i "%%A"=="moved" (set "SRC_MOVED=%%B") else if /i "%%A"=="need" (set "SRC_NEED=%%B") else (
        set "SRC_GAME=%%A"
        set "SRC_LABEL=%%B"
        set "SRC_PARTS=%%C"
    )
)
if not defined SRC_NEED goto :env_other
call :banner
call :step 2 "Where is the %SRC_LABEL% game file?"
call :show "  World:     " WORLD_NAME
echo.
echo   %DIM%MSHIFY needs the file this world was made from to load the game's own lights,%R%
echo   %DIM%sky dome and props:  %SRC_NEED%%R%
if /i "%PICK%"=="tfu2_360" if not defined LAST_LP2 set "LAST_LP2=%USERPROFILE%\Game Assets\Force Unleashed 2 PC_XBOX\LevelPacks"
if /i "%PICK%"=="tfu2_360" call :show "  Last used:  " LAST_LP2
if /i not "%PICK%"=="tfu2_360" if defined LAST_LP call :show "  Last used:  " LAST_LP
echo.
echo   %KEY%[Enter]%R% go on without     %KEY%L%R% last used     %KEY%B%R% browse     or paste a file / folder path
set "_IN="
set /p "_IN=  %ACC%>%R% "
if not defined _IN goto :env_other
if /i "%_IN%"=="H" goto :menu
if /i "%_IN%"=="L" (
    if /i "%PICK%"=="tfu2_360" (set "_IN=%LAST_LP2%") else (set "_IN=%LAST_LP%")
)
if /i "%_IN%"=="B" call :ask_browse_only _IN "Select the folder with the game file (LevelPacks / _data / Maps)" LAST_LP
if not defined _IN goto :env_other
set "LINKSRC=%_IN:"=%"
echo.
%PY% "%SCRIPT%" world-link "%WORLD%" "%LINKSRC%"
if errorlevel 1 (
    call :pause_short
    goto :env_redetect
)
if /i "%PICK%"=="tfu2_360" set "LAST_LP2=%LINKSRC%"
call :save_settings
goto :env_redetect
:env_props
call :banner
call :step 2 "Where is your Force Unleashed (Wii) PropData folder?"
if defined LAST_PROPS call :show "  Last used:  " LAST_PROPS
echo.
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder PROPS "Select your Force Unleashed (Wii) PropData folder" 0 LAST_PROPS
if defined GOHOME goto :menu
if not defined PROPS goto :env_props
if not exist "%PROPS%\" goto :env_props
:env_options
call :banner
call :step 3 "What should come over?"
call :name_note
call :show "  World:     " WORLD_NAME
call :show "  PropData:  " PROPS
echo.
set "ENV_LEVEL=auto"
:env_dry
%PY% "%SCRIPT%" world-env "%WORLD%" "%PROPS%" --level "%ENV_LEVEL%" --dry-run
if errorlevel 3 goto :env_ask_level
if errorlevel 1 (
    echo.
    echo   %ERR%The level could not be read - check the PropData folder and the level code.%R%
    echo   %DIM%If this world is not from TFU Wii at all, press Enter at "Which game port" instead of 1.%R%
    call :pause_short
    goto :env_pick
)
echo.
set "_LV="
set /p "_LV=   Level code %DIM%[Enter = the one above]%R% %ACC%>%R% "
if /i "%_LV%"=="H" goto :menu
if defined _LV set "ENV_LEVEL=%_LV%"
goto :env_scale
:env_ask_level
echo.
echo   %DIM%This world was not converted by MSHIFY, so its TFU level is not known.%R%
echo   %DIM%Type the TFU Wii level it is, e.g. %KEY%NS%R%%DIM% ^(Nar Shaddaa^), JT, FE, RH ... - MSHIFY remembers it.%R%
set "_LV="
set /p "_LV=   Level code %ACC%>%R% "
if /i "%_LV%"=="H" goto :menu
if not defined _LV goto :env_ask_level
set "ENV_LEVEL=%_LV%"
echo.
goto :env_dry
:env_scale
set "ENV_SCALE="
set /p "ENV_SCALE=   Scale %DIM%[Enter = the one above, the scale the world was made with]%R% %ACC%>%R% "
if /i "%ENV_SCALE%"=="H" goto :menu
if not defined ENV_SCALE set "ENV_SCALE=auto"
echo.
set "PARTS="
choice /c YNH /n /m "   Sky + fog   (world1\<world>.sky: fog colour / range, far clip)      [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,sky"
choice /c YNH /n /m "   Sky dome    (the level's dome model + textures into world1)       [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,dome"
choice /c YNH /n /m "   Lights      (<world>.LGT: sun, ambient, every chunk light)         [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,lights"
choice /c YNH /n /m "   Brighter models (baked TFU light is half strength; shadows stay)  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,brighten"
choice /c YNH /n /m "   Sun flare + wind  (<world>.fx; your other effects stay)            [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,flare,wind"
choice /c YNH /n /m "   Destructible props (breakable ones -> destructablebuilding + chunks) [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,destruct"
choice /c YNH /n /m "   Turrets / cannons (usable guns with stock weapons + effects)       [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "TURDEST=world"
if errorlevel 2 goto :env_tur_done
set "PARTS=%PARTS%,turrets"
choice /c WSH /n /m "      Put them  [W] in the world   [S] in Sides\tur (your tur.lvl)  [H] home "
if errorlevel 3 goto :menu
if errorlevel 2 set "TURDEST=side"
:env_tur_done
choice /c YNH /n /m "   Ships / walkers (-> vehicle spawns of the matching stock vehicle)  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,ships"
choice /c YNH /n /m "   Elevators (ride when a unit steps on - animation + regions + mission script)  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,elevators"
choice /c YNH /n /m "   Pickups (holocron = hero, health packs, Force power = endurance; no collision)  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,pickups"
echo   %DIM%Terrain: a ground just under the level's lowest floors ^(hidden by the level, catches%R%
echo   %DIM%anything that falls through, gives grass / AI a ground^). Replaces the world's .ter.%R%
choice /c YNH /n /m "   Terrain under the level                                            [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 set "PARTS=%PARTS%,terrain"
choice /c YNH /n /m "   Music (the level's TFU music as streams + the mission scripts)     [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "AUDIODIR="
if errorlevel 2 goto :env_music_done
set "PARTS=%PARTS%,music"
if not defined LAST_AUDIO set "LAST_AUDIO=%USERPROFILE%\Game Assets\Force Unleashed Wii\Audio"
echo.
echo   %DIM%The Force Unleashed Wii Audio folder ^(music_*.wav / mx*_lp.wav^).%R%
call :show "  Last used:  " LAST_AUDIO
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder AUDIODIR "Select the Force Unleashed Wii Audio folder" 0 LAST_AUDIO
if defined GOHOME goto :menu
:env_music_done
choice /c YNH /n /m "   Animated props (doors, arms, holograms ... munged into \munged)    [Y/N]  [H] home "
if errorlevel 3 goto :menu
set "ANIMDIR="
if errorlevel 2 goto :env_parts_done
set "PARTS=%PARTS%,anims"
if not defined LAST_ANIMS set "LAST_ANIMS=%USERPROFILE%\Game Assets\Force Unleashed Wii\Animations"
echo.
echo   %DIM%The Force Unleashed Wii Animations folder ^(the .anm files; props whose animation is in%R%
echo   %DIM%the PropData archives are found there too^).%R%
call :show "  Last used:  " LAST_ANIMS
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder ANIMDIR "Select the Force Unleashed Wii Animations folder" 0 LAST_ANIMS
if defined GOHOME goto :menu
:env_parts_done
if not defined PARTS goto :menu
set "DOMES=main"
echo.
echo   %DIM%Domes: [M] the main one (the level's theme chunk)   [A] all of them   or type names%R%
set "DOMEIN="
set /p "DOMEIN=   Domes %DIM%[Enter = M]%R% %ACC%>%R% "
if /i "%DOMEIN%"=="H" goto :menu
if /i "%DOMEIN%"=="A" set "DOMES=all"
if defined DOMEIN if /i not "%DOMEIN%"=="A" if /i not "%DOMEIN%"=="M" set "DOMES=%DOMEIN%"
echo.
echo   %DIM%Use the same mirror fix the world was converted with.%R%
choice /c YNCH /n /m "   Mirror fix?  [Y] yes, X Y Z + turn upright   [N] none   [C] custom  [H] home "
if errorlevel 4 goto :menu
set "MIRROR=xyz"
set "ROTATE=x:180"
if errorlevel 3 goto :env_custom_mirror
if errorlevel 2 (
    set "MIRROR=none"
    set "ROTATE=none"
)
goto :env_confirm
:env_custom_mirror
set "MIRROR="
set /p "MIRROR=   Mirror axes %DIM%(e.g. xyz; Enter = none)%R% %ACC%>%R% "
if /i "%MIRROR%"=="H" goto :menu
if not defined MIRROR set "MIRROR=none"
set "ROTATE="
set /p "ROTATE=   Then turn %DIM%(e.g. x:180; Enter = none)%R% %ACC%>%R% "
if /i "%ROTATE%"=="H" goto :menu
if not defined ROTATE set "ROTATE=none"
:env_confirm
echo.
echo   %DIM%Domes, animated props and destructible props MSHIFY already made in this world are kept%R%
echo   %DIM%^(their .msh is not written again^) unless you rebuild them.%R%
choice /c NYH /n /m "   Already made parts:  [N] keep them   [Y] rebuild them  [H] home "
if errorlevel 3 goto :menu
set "REDO="
if errorlevel 2 set "REDO=--redo"
echo.
echo   %DIM%Changed files keep a .mshify.bak copy. Lights named TFU_... are replaced on a re-run,%R%
echo   %DIM%your own lights and effects stay.%R%
choice /c YNH /n /m "   Start?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if errorlevel 2 goto :menu
call :save_settings
echo.
%PY% "%SCRIPT%" world-env "%WORLD%" "%PROPS%" --level "%ENV_LEVEL%" --scale "%ENV_SCALE%" --parts "%PARTS:~1%" --domes "%DOMES%" --mirror "%MIRROR%" --rotate "%ROTATE%" --anims "%ANIMDIR%" --audio "%AUDIODIR%" --turret-dest %TURDEST% %REDO%
echo.
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit


rem ==========================================================================
rem  7  Scale the .msh files of a folder
rem ==========================================================================
:ren_in
call :banner
call :step 1 "Which world?"
if defined LAST_WORLD call :show "  Last used:  " LAST_WORLD
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder path
call :ask_folder WORLD "Select the BF2 world folder (Worlds\ABC)" 0 LAST_WORLD
if defined GOHOME goto :menu
if not defined WORLD goto :menu
:ren_name
call :banner
call :step 2 "New world name?"
call :show "  World:  " WORLD
echo   %DIM%3 letters / numbers, e.g. NAR. The world folder, its files, Common\scripts\^<id^>,%R%
echo   %DIM%Common\mission\^<id^>*.req, mission.req, addme.lua and the localize Scope are renamed.%R%
echo   %DIM%Sound banks / music keep their names.%R%
echo.
set "NEWID="
set /p "NEWID=  %ACC%>%R% "
if /i "%NEWID%"=="H" goto :menu
if not defined NEWID goto :ren_name
echo.
%PY% "%SCRIPT%" world-rename "%WORLD%" "%NEWID%" --dry-run
if errorlevel 1 (
    call :pause_short
    goto :ren_name
)
echo.
choice /c YNH /n /m "   Rename it?  [Y/N]  [H] home "
if errorlevel 2 goto :menu
call :banner
call :step 3 "Renaming"
%PY% "%SCRIPT%" world-rename "%WORLD%" "%NEWID%"
echo.
pause
goto :menu

:scalemsh_in
call :banner
call :step 1 "Which folder (or .msh file)?"
echo   %DIM%Every .msh in it is scaled about its own origin: vertices, model positions, bounding%R%
echo   %DIM%boxes and collision. Objects already placed in a .wld keep their positions - for a whole%R%
echo   %DIM%level use option 6. Originals go to C:\BF2_ModTools\_mshify_backups.%R%
echo.
if defined LAST_BEAUT call :show "  Last used:  " LAST_BEAUT
echo   %KEY%[Enter]%R% browse     %KEY%L%R% last used     or paste a folder / file path
call :ask_folder BEAUT "Select the folder with the .msh files to scale" 0 LAST_BEAUT
if defined GOHOME goto :menu
if not defined BEAUT goto :menu
if not exist "%BEAUT%" (
    echo.
    echo   %ERR%That folder or file does not exist.%R%
    call :pause_short
    goto :scalemsh_in
)
call :banner
call :step 2 "How much bigger?"
call :show "  From:  " BEAUT
echo.
echo   %DIM%Now:%R%
del "%TEMP%\mshify_scale_rec.txt" 2>nul
%PY% "%SCRIPT%" scale-info "%BEAUT%" --out "%TEMP%\mshify_scale_rec.txt"
echo.
echo   %DIM%1.25 = a quarter bigger, 1.5 = half again, 2 = double, 0.5 = half the size.%R%
call :ask_factor
if /i "%FACTOR%"=="H" goto :menu
if not defined FACTOR goto :scalemsh_in
choice /c NYH /n /m "   Also the .msh files in sub-folders?  [N/Y]  [H] home "
if errorlevel 3 goto :menu
set "REC=0"
if errorlevel 2 set "REC=1"
echo.
choice /c YNH /n /m "   Start?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if errorlevel 2 goto :menu
call :save_settings
echo.
%PY% "%SCRIPT%" scale-msh "%BEAUT%" %FACTOR% --recursive %REC%
echo.
echo   %DIM%Running it again scales again - the originals stay in _mshify_backups.%R%
choice /c YNH /n /m "   Do something else?  [Y/N]  [H] home "
if errorlevel 3 goto :menu
if not errorlevel 2 goto :menu
goto :quit

rem ==========================================================================
rem  helpers
rem ==========================================================================
:banner
cls
echo.
echo   %ACC%+====================================================================+%R%
echo   %ACC%^|%R%  %TTL%M S H I F Y%R%     %KEY%game models  -^>  Star Wars Battlefront II%R%         %ACC%^|%R%
echo   %ACC%^|%R%  %DIM%.msh / .odf / .wld   TFU Wii - FBX - glTF - OBJ - GTO - beautify%R%  %ACC%^|%R%
echo   %ACC%+====================================================================+%R%
exit /b

:step
echo.
echo   %ACC%-- STEP %~1 ---------------------------------------------------------%R%
echo   %KEY%%~2%R%  %DIM%^(H = back to the menu^)%R%
echo.
exit /b

:ask_scale
rem  %1 game id (blank = from the files of %4), %2 multiplies the factor (0.01 for option 1), %3 the Enter default
set "SCALE="
set "REC_SCALE="
del "%TEMP%\mshify_scale_hint.txt" 2>nul
%PY% "%SCRIPT%" scale-hint "%~4" --game "%~1" --base %~2 --out "%TEMP%\mshify_scale_hint.txt"
if exist "%TEMP%\mshify_scale_hint.txt" set /p REC_SCALE=<"%TEMP%\mshify_scale_hint.txt"
if not defined REC_SCALE set "REC_SCALE=%~3"
set /p "SCALE=   Scale %DIM%[Enter = %~3   R = recommended %REC_SCALE%]%R% %ACC%>%R% "
if /i "%SCALE%"=="R" set "SCALE=%REC_SCALE%"
if not defined SCALE set "SCALE=%~3"
exit /b

:ask_factor
rem  options 6 / 7: FACTOR = the typed factor; R or Enter = the recommendation scale-info wrote (if it made one)
set "FACTOR="
set "REC_SCALE="
if exist "%TEMP%\mshify_scale_rec.txt" set /p REC_SCALE=<"%TEMP%\mshify_scale_rec.txt"
if defined REC_SCALE (
    set /p "FACTOR=   Factor %DIM%[Enter or R = recommended %REC_SCALE%]%R% %ACC%>%R% "
) else (
    set /p "FACTOR=   Factor %ACC%>%R% "
)
if /i "%FACTOR%"=="R" set "FACTOR=%REC_SCALE%"
if not defined FACTOR if defined REC_SCALE set "FACTOR=%REC_SCALE%"
exit /b

:show
rem  %1 = label, %2 = variable name (printed without re-parsing its value)
setlocal EnableDelayedExpansion
set "_LBL=%~1"
echo !_LBL!%KEY%!%~2!%R%
endlocal
exit /b

:yesno
setlocal EnableDelayedExpansion
if "!%~1!"=="1" (echo %~2%OK%yes%R%) else (echo %~2%DIM%no%R%)
endlocal
exit /b

:ask_folder
rem  %1 = result variable, %2 = dialog title, %3 = 1 to allow "New folder", %4 = last-used variable
set "%~1="
set "_IN="
set /p "_IN=  %ACC%>%R% "
if not defined _IN goto :ask_browse
set "_IN=%_IN:"=%"
if /i "%_IN%"=="L" (
    call set "%~1=%%%~4%%"
    goto :ask_clean
)
set "%~1=%_IN%"
goto :ask_clean
:ask_browse
set "_DESC=%~2"
call set "_START=%%%~4%%"
set "_NEWBTN=%~3"
set "_PICK="
for /f "usebackq delims=" %%P in (`powershell -NoProfile -STA -ExecutionPolicy Bypass -Command "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; $o=New-Object System.Windows.Forms.Form -Property @{TopMost=$true}; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description=$env:_DESC; $d.ShowNewFolderButton=($env:_NEWBTN -eq '1'); if($env:_START -and (Test-Path -LiteralPath $env:_START)){$d.SelectedPath=$env:_START}; if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath}"`) do set "_PICK=%%P"
set "%~1=%_PICK%"
:ask_clean
call set "_V=%%%~1%%"
if not defined _V exit /b
rem  a trailing backslash would escape the closing quote when passed to Python
if "%_V:~-1%"=="\" set "%~1=%_V%."
exit /b

:ask_browse_only
rem  %1 = result variable, %2 = dialog title, %3 = last-used variable
set "_DESC=%~2"
call set "_START=%%%~3%%"
set "_PICK="
for /f "usebackq delims=" %%P in (`powershell -NoProfile -STA -ExecutionPolicy Bypass -Command "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; $o=New-Object System.Windows.Forms.Form -Property @{TopMost=$true}; $d=New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description=$env:_DESC; $d.ShowNewFolderButton=$false; if($env:_START -and (Test-Path -LiteralPath $env:_START)){$d.SelectedPath=$env:_START}; if($d.ShowDialog($o) -eq 'OK'){$d.SelectedPath}"`) do set "_PICK=%%P"
set "%~1=%_PICK%"
exit /b

:find_python
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)" >nul 2>&1 && set "PY=py -3"
if defined PY exit /b
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 6) else 1)" >nul 2>&1 && set "PY=python"
exit /b

:save_settings
setlocal EnableDelayedExpansion
if not defined PROPS set "PROPS=!LAST_PROPS!"
if not defined SCENE set "SCENE=!LAST_SCENE!"
if not defined TEXDIR set "TEXDIR=!LAST_TEX!"
if not defined BEAUT set "BEAUT=!LAST_BEAUT!"
if not defined WORLD set "WORLD=!LAST_WORLD!"
if not defined ANIMDIR set "ANIMDIR=!LAST_ANIMS!"
if not defined AUDIODIR set "AUDIODIR=!LAST_AUDIO!"
> "%SETTINGS%" (
    echo PROPS=!PROPS!
    echo OUT=!OUT!
    echo SCENE=!SCENE!
    echo TEX=!TEXDIR!
    echo BEAUT=!BEAUT!
    echo WORLD=!WORLD!
    echo ANIMS=!ANIMDIR!
    echo AUDIO=!AUDIODIR!
    echo LP=!LAST_LP!
    echo LP2=!LAST_LP2!
    echo FB=!LAST_FB!
    echo LSWGAME=!LAST_LSWGAME!
)
endlocal
exit /b

:pause_short
echo.
echo   %DIM%Press any key to try again...%R%
pause >nul
exit /b

:no_script
echo.
echo   %ERR%mshify.py was not found next to this .bat file.%R%
echo   %DIM%Keep both files in the same folder.%R%
echo.
pause
exit /b 1

:no_python
echo.
echo   %ERR%Python 3 was not found.%R%
echo   %DIM%Install it from https://www.python.org/downloads/ and tick%R%
echo   %DIM%"Add python.exe to PATH" during setup, then run this file again.%R%
echo.
pause
exit /b 1

:quit
echo.
echo   %DIM%MSHIFY - may the Force be with you.%R%
endlocal
exit 0

rem ---- note: worlds over 900 objects get blank prop names ----
:name_note
echo   %DIM%Note: if the world has more than 900 objects, MSHIFY strips the names of the plain props%R%
echo   %DIM%in the .wld / .lyr ^(Object^(""...^)^) - SWBF2 only loads about 1024 / 2048 NAMED objects, the%R%
echo   %DIM%rest are invisible. Doors, turrets, CPs and names your scripts use keep theirs. Undo: world-unname --undo%R%
echo.
exit /b 0
