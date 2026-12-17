import { Layers3 } from 'lucide-react'

export type WorkspaceView = 'ask' | 'knowledge-base'

interface AppHeaderProps {
  activeView: WorkspaceView
  onViewChange: (view: WorkspaceView) => void
}

export function AppHeader({
     activeView,
     onViewChange,
     }: AppHeaderProps) {

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b bg-background px-5">
      <div className="flex items-center gap-3">
        <div className="flex size-8 items-center justify-center rounded-lg bg-accent text-primary">
          <Layers3 className="size-5" />
        </div>

        <span className="text-sm font-semibold">
          Document Assistant
        </span>

        <span className="hidden text-muted-foreground sm:inline">
          /
        </span>

        <span className="hidden text-sm text-muted-foreground sm:inline">
          Workspace
        </span>
      </div>

        <div className="flex items-center gap-5">
            <nav
                aria-label="Workspace navigation"
                className="flex items-center gap-1"
            >
                {([
                ['ask', 'Ask'],
                ['knowledge-base', 'Knowledge base'],
                ] as const).map(([view, label]) => (
                <button
                    key={view}
                    type="button"
                    aria-pressed={activeView === view}
                    onClick={() => onViewChange(view)}
                    className={`rounded-md px-3 py-1.5 text-xs
                    font-medium transition-colors ${
                        activeView === view
                        ? 'bg-accent text-primary'
                        : 'text-muted-foreground hover:bg-muted'
                    }`}
                >
                    {label}
                </button>
                ))}
            </nav>
        </div>
     
    </header>
  )
}