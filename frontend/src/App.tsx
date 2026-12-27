import { useSnapshots, SnapshotDate, type Seat } from "./enterprise";
import { EnterprisePanel, type Feedbacks, type ChangeFeedback } from "./EnterprisePanel";
import "./enterprise.css";
import { MouseEvent, useEffect, useRef, useState } from "react";
import { CharacterWalker } from "./CharacterWalker";
import { CHARACTER_INITIAL_POSITION, type CharacterPoint } from "./characterWalk";
import { framePhotoPaths } from "./framePhotos";
import { grandmaHotspots, grandmaWindowVisitorFrame, type GrandmaHotspot } from "./grandmaHotspots";
import { buildWalkPathAroundObstacles, officeWalkObstacles, toPercentRect } from "./officeObstacles";
import { hotspotWalkTarget, officeHotspots, type OfficeHotspot } from "./officeHotspots";
const shepherdLogo = "/assets/brand/harvey-headphones-coffee.jpg";

const officeMapImage = "/assets/white-door-office-left.jpg";
const grandmaPanelImage = "/assets/white-door-grandma-panel.jpg";
const dialogBoxImage = "/assets/ui/dialog-box.jpg";
const windowVisitorImage = "/assets/ui/window-visitor-cutout.png";

const GRANDMA_DIALOGUE_LINE_DELAY_MS = 2000;
type PanelMode = "grandma" | "followList" | "developerTasks" | "dashboard";

type GrandmaState = "idle" | "milkBottle" | "window" | "envelope" | "menu" | "computerScreen" | "door" | "doorbell" | "windowVisitor" | "silent";
type ClickSparkState = {
  id: string;
  x: number;
  y: number;
  epoch: number;
};

function OfficeMapPanel({
  roster,
  feedback,
  doorbellBuzzCount,
  onHotspotClick
}: {
  roster: Seat[];
  feedback: Feedbacks;
  doorbellBuzzCount: number;
  onHotspotClick: (hotspot: OfficeHotspot) => void;
}) {
  const [walkPath, setWalkPath] = useState<CharacterPoint[]>([]);
  const [walkerPosition, setWalkerPosition] = useState<CharacterPoint>(CHARACTER_INITIAL_POSITION);
  const [clickSpark, setClickSpark] = useState<ClickSparkState | null>(null);
  const clickSparkEpochRef = useRef(0);
  const pendingHotspotRef = useRef<OfficeHotspot | null>(null);
  function handleWalkTargetClick(event: MouseEvent<HTMLDivElement>) {
    pendingHotspotRef.current = null;
    const rect = event.currentTarget.getBoundingClientRect();
    if (!rect.width || !rect.height) {
      setWalkPath(buildWalkPathAroundObstacles(walkerPosition, { x: 50, y: 72 }));
      return;
    }
    const clickedPoint = {
      x: Math.max(0, Math.min(100, ((event.clientX - rect.left) / rect.width) * 100)),
      y: Math.max(0, Math.min(100, ((event.clientY - rect.top) / rect.height) * 100))
    };
    setWalkPath(buildWalkPathAroundObstacles(walkerPosition, clickedPoint));
  }

  function handleOfficeHotspotButtonClick(hotspot: OfficeHotspot) {
    setClickSpark({
      id: hotspot.id,
      x: hotspot.x + hotspot.width / 2,
      y: hotspot.y + hotspot.height / 2,
      epoch: clickSparkEpochRef.current += 1
    });
    const nextPath = buildWalkPathAroundObstacles(walkerPosition, hotspotWalkTarget(hotspot));
    if (nextPath.length === 0) {
      pendingHotspotRef.current = null;
      onHotspotClick(hotspot);
      return;
    }
    pendingHotspotRef.current = hotspot;
    setWalkPath(nextPath);
  }

  function handleWalkerArrive() {
    if (!pendingHotspotRef.current) return;
    const arrivedHotspot = pendingHotspotRef.current;
    pendingHotspotRef.current = null;
    onHotspotClick(arrivedHotspot);
  }

  useEffect(() => {
    function handleTestArrive() {
      handleWalkerArrive();
    }
    window.addEventListener("character-walker-arrived", handleTestArrive);
    return () => window.removeEventListener("character-walker-arrived", handleTestArrive);
  }, [onHotspotClick]);

  return (
    <section className="office-map-panel" role="region" aria-label="办公室地图热点区">
      <div className="office-map-stage" data-testid="office-map-frame">
        <img className="office-map-image" src={officeMapImage} alt="左侧办公室地图" />
        <div
          className="office-walk-target-layer"
          data-testid="office-walk-target-layer"
          aria-label="点击办公室地图移动角色"
          onClick={handleWalkTargetClick}
        />
        <CharacterWalker path={walkPath} onPositionChange={setWalkerPosition} onArrive={handleWalkerArrive} />
        {doorbellBuzzCount > 0 && (
          <div className="doorbell-buzz-list" aria-label="门铃声音提示">
            {Array.from({ length: doorbellBuzzCount }).map((_, index) => (
              <span className="doorbell-buzz" key={`buzz-${index}`}>bzzz</span>
            ))}
          </div>
        )}
        <div className="office-hotspot-layer">
          {officeHotspots.map((slot) => {
            const member = slot.seat === undefined ? undefined : roster.find(p => p.seatId === slot.seat);
            if (slot.type === "computer" && !member) return null;
            const hotspot = member ? { ...slot, label: member.displayName, developerId: member.personId } : slot;
            const count = member?.contactTasks.filter(t=>!feedback[t.recordId!]?.done).length ?? 0;
            const countText = "待跟进 "+count;
            const caption = hotspot.label+" · "+countText;
            return (
              <button
                key={hotspot.id}
                className={`transparent-hotspot office-hotspot hotspot-${hotspot.type}`}
                style={{
                  left: `${hotspot.x}%`,
                  top: `${hotspot.y}%`,
                  width: `${hotspot.width}%`,
                  height: `${hotspot.height}%`
                }}
                type="button"
                aria-label={
                  hotspot.type === "dashboard"
                    ? "打开 Project Dashboard pick me!"
                    : hotspot.type === "computer"
                      ? caption
                      : hotspot.label
                }
                title={member ? countText : hotspot.label}
                onClick={() => handleOfficeHotspotButtonClick(hotspot)}
              >
                {hotspot.type === "computer" ? (
                  count > 0 && <span aria-hidden="true" className="seat-badge">{count}</span>
                ) : null}
              </button>
            );
          })}
        </div>
        {clickSpark && (
          <ClickSpark
            key={clickSpark.epoch}
            className="office-click-spark"
            id={`office-click-spark-${clickSpark.id}`}
            tone="dark"
            x={clickSpark.x}
            y={clickSpark.y}
          />
        )}
      </div>
    </section>
  );
}

function GrandmaHome({
  grandmaState,
  selectedFramePhoto,
  onClearFramePhoto,
  onGrandmaHotspotClick,
  onOpenPanel
}: {
  grandmaState: GrandmaState;
  selectedFramePhoto: string | null;
  onClearFramePhoto: () => void;
  onGrandmaHotspotClick: (hotspot: GrandmaHotspot) => void;
  onOpenPanel: (mode: PanelMode) => void;
}) {
  const [clickSpark, setClickSpark] = useState<ClickSparkState | null>(null);
  const clickSparkEpochRef = useRef(0);

  function handleGrandmaHotspotButtonClick(hotspot: GrandmaHotspot) {
    setClickSpark({
      id: hotspot.id,
      x: hotspot.x + hotspot.width / 2,
      y: hotspot.y + hotspot.height / 2,
      epoch: clickSparkEpochRef.current += 1
    });
    onGrandmaHotspotClick(hotspot);
  }

  return (
    <div className="grandma-home">
      {selectedFramePhoto ? (
        <div className="frame-photo-view" role="region" aria-label="相框照片展示">
          <div className="frame-photo-composition">
            <img className="frame-photo-image" src={selectedFramePhoto} alt="随机相框照片" />
          </div>
          <button className="frame-photo-close" type="button" aria-label="关闭相框照片" onClick={onClearFramePhoto}>x</button>
          {grandmaState !== "idle" && <GrandmaDialogue state={grandmaState} onOpenPanel={onOpenPanel} />}
        </div>
      ) : (
        <div className="grandma-stage">
          <img className="grandma-image" src={grandmaPanelImage} alt="奶奶电脑桌" />
          {grandmaState === "windowVisitor" && (
            <div
              className="grandma-window-visitor-view"
              role="region"
              aria-label="奶奶窗户小黑人展示"
              style={{
                left: `${grandmaWindowVisitorFrame.x}%`,
                top: `${grandmaWindowVisitorFrame.y}%`,
                width: `${grandmaWindowVisitorFrame.width}%`,
                height: `${grandmaWindowVisitorFrame.height}%`
              }}
            >
              <img className="grandma-window-visitor-image" src={windowVisitorImage} alt="窗外的小黑人" />
            </div>
          )}
          <div className="grandma-hotspot-layer">
            {grandmaHotspots.map((hotspot) => (
              <button
                key={hotspot.id}
                className={`transparent-hotspot grandma-hotspot`}
                style={{
                  left: `${hotspot.x}%`,
                  top: `${hotspot.y}%`,
                  width: `${hotspot.width}%`,
                  height: `${hotspot.height}%`
                }}
                type="button"
                aria-label={hotspot.label}
                title={hotspot.label}
                onClick={() => handleGrandmaHotspotButtonClick(hotspot)}
              >

              </button>
            ))}
          </div>
          {clickSpark && (
            <ClickSpark
              key={clickSpark.epoch}
              className="grandma-click-spark"
              id={`grandma-click-spark-${clickSpark.id}`}
              tone="dark"
              x={clickSpark.x}
              y={clickSpark.y}
            />
          )}
          <GrandmaDialogue state={grandmaState} onOpenPanel={onOpenPanel} />
        </div>
      )}
    </div>
  );
}

function ClickSpark({
  className,
  id,
  tone,
  x,
  y
}: {
  className: string;
  id: string;
  tone: "dark" | "light";
  x: number;
  y: number;
}) {
  return (
    <span
      className={`click-spark click-spark-${tone} ${className}`}
      data-testid={id}
      aria-hidden="true"
      style={{ left: `${x}%`, top: `${y}%` }}
    />
  );
}

function GrandmaDialogue({ state, onOpenPanel }: { state: GrandmaState; onOpenPanel: (mode: PanelMode) => void }) {
  const dialogueLines = state === "menu" || state === "silent" ? [] : grandmaDialogueText(state);
  const [visibleLineCount, setVisibleLineCount] = useState(1);

  useEffect(() => {
    setVisibleLineCount(1);
    if (dialogueLines.length <= 1) return;

    const timers = dialogueLines.slice(1).map((_, index) => (
      window.setTimeout(() => setVisibleLineCount(index + 2), (index + 1) * GRANDMA_DIALOGUE_LINE_DELAY_MS)
    ));

    return () => timers.forEach((timer) => window.clearTimeout(timer));
  }, [state, dialogueLines.length]);

  if (state === "silent") return null;

  if (state === "menu") {
    return (
      <div className="grandma-dialog-list grandma-menu-list">
        {[
          ["Today’s contacts", "followList"],
          ["Project Dashboard", "dashboard"]
        ].map(([label, mode]) => (
          <button
            className="grandma-dialog grandma-menu-option"
            key={label}
            type="button"
            onClick={() => onOpenPanel(mode as PanelMode)}
          >
            {label}
          </button>
        ))}
      </div>
    );
  }

  return (
    <div className="grandma-dialog-list">
      {dialogueLines.slice(0, visibleLineCount).map((line) => (
        <div className="grandma-dialog" key={`${state}-${line}`}>
          <img className="grandma-dialog-frame" src={dialogBoxImage} alt="" aria-hidden="true" />
          <p>{line}</p>
        </div>
      ))}
    </div>
  );
}

function grandmaDialogueText(state: GrandmaState) {
  if (state === "milkBottle") {
    return splitDialogueText("That's my milk.\nI have osteoporosis.");
  }
  if (state === "window") {
    return splitDialogueText("If you're going to die, don't do it here.");
  }
  if (state === "windowVisitor") {
    return [];
  }
  if (state === "door") {
    return splitDialogueText("GO TO HELL");
  }
  if (state === "doorbell") {
    return splitDialogueText("DO NOT PUSH THIS BUTTON");
  }
  if (state === "envelope") {
    return splitDialogueText("Back off.\nThat's my resignation letter.");
  }
  if (state === "computerScreen") {
    return splitDialogueText("Use the computer on the map, not mine.\nThis one has survived enough.");
  }
  return splitDialogueText("Don't stare.\nClick something useful.");
}

export function splitDialogueText(text: string) {
  const newlineParts = text.split(/\r?\n/).map((part) => part.trim()).filter(Boolean);
  if (newlineParts.length > 1) return newlineParts;
  return (text.match(/[^。？！.!?]+[。？！.!?]+|[^。？！.!?]+$/g) ?? [])
    .map((part) => part.trim())
    .filter(Boolean);
}

export default function App() {
  const source = useSnapshots();
  const data = source.office;
  const [owner, setOwner] = useState("");
  const [mode, setMode] = useState<PanelMode>("grandma");
  const [feedback, setFeedback] = useState<Feedbacks>({});
  const snapshotId = data?.data.snapshot.snapshotId;
  useEffect(() => {
    setOwner("");
    setFeedback({});
    setMode("grandma");
  }, [snapshotId]);

  const change: ChangeFeedback = (id, update) => {
    setFeedback(prev=>({...prev, [id]:{...prev[id],...update}}));
  };
  const [grandma, setGrandma] = useState<GrandmaState>("idle");
  const [photo, setPhoto] = useState<string | null>(null);
  const [buzz, setBuzz] = useState(0);
  const timers = useRef<number[]>([]);
  useEffect(() => () => timers.current.forEach(window.clearTimeout), []);
  function openPanel(panel: PanelMode, person = "") {
    setOwner(person);
    setMode(panel);
  }
  function officeClick(hotspot: OfficeHotspot) {
    if (hotspot.type === "computer") {
      openPanel("developerTasks", hotspot.developerId);
    } else if (hotspot.type === "dashboard") {
      openPanel("dashboard");
    } else {
      setMode("grandma");
      setPhoto(null);
      if (hotspot.action === "showRandomFramePhoto") {
        setPhoto(framePhotoPaths[Math.floor(Math.random() * framePhotoPaths.length)]);
        setGrandma("idle");
      } else if (hotspot.type === "doorbell") {
        timers.current.forEach(window.clearTimeout);
        setBuzz(1);
        setGrandma("silent");
        timers.current = [window.setTimeout(() => setBuzz(2), 2000),
          window.setTimeout(() => setGrandma("doorbell"), 5000), window.setTimeout(() => setBuzz(0), 10000)];
      } else if (hotspot.type === "door") setGrandma("door");
    }
  }
  function grandmaClick(hotspot: GrandmaHotspot) {
    const states = { showMilkLine: "milkBottle", showWindowLine: "windowVisitor",
      showEnvelopeLine: "envelope", showGrandmaMenu: "menu", showComputerLine: "computerScreen" } as const;
    setGrandma(states[hotspot.action]);
  }

  return <main className="desktop">
    <header className="office-header"><div className="office-brand">
      <img className="brand-avatar" src={shepherdLogo} alt="Harvey with headphones and coffee" />
      <div><div className="office-kicker">MENTAL HEALTH AND FISHING</div>
        <div className="office-title-line"><h1>Fear didn't make me blind.</h1>
        </div>
      </div></div><SnapshotDate source={source}/>
    </header>
    <section className="white-door-layout" data-mode={mode} aria-label="白门 PMO 助手 MVP">
      <OfficeMapPanel roster={data?.seats ?? []} feedback={feedback}
        doorbellBuzzCount={buzz} onHotspotClick={officeClick} />
      <div className="grandma-column"><section className="grandma-panel" aria-label="奶奶功能面板">
        <div className="grandma-frame" data-testid="grandma-frame">
          {mode !== "grandma" && <button className="panel-close" aria-label="关闭功能面板" onClick={() => setMode("grandma")}>x</button>}
          {mode === "grandma" ? <GrandmaHome grandmaState={grandma} selectedFramePhoto={photo}
            onClearFramePhoto={() => setPhoto(null)} onGrandmaHotspotClick={grandmaClick} onOpenPanel={openPanel} />
          : data ? <EnterprisePanel key={snapshotId+":"+mode+":"+owner} office={data} view={mode} member={owner}
              change={change} feedback={feedback} open={openPanel} />
          : <section className="panel-content" role="status">{source.loading ? "加载企业快照…" : "快照不可用，请使用顶部重试。"}</section>}
        </div>
      </section></div>
    </section>
    <footer className="taskbar">
      <button className="task-pill sunken task-button" onClick={()=>openPanel("followList")}>FOLLOW-UP QUEUE</button>
    </footer>
  </main>;
}
