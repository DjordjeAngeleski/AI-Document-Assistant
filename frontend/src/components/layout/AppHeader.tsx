import type { ReactNode } from 'react'
import { Layers3 } from 'lucide-react'

export type WorkspaceView = 'ask' | 'knowledge-base'

interface AppHeaderProps {
  sidebarTrigger?: ReactNode
  activeView: WorkspaceView
  onViewChange: (view: WorkspaceView) => void
}

export function AppHeader({
  activeView,
  onViewChange,
  sidebarTrigger,
}: AppHeaderProps) {
  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-2 border-b bg-background px-3 sm:px-5">
      <div className="flex min-w-0 items-center gap-2 sm:gap-3">
        {sidebarTrigger}
        <div className="flex size-8 items-center justify-center rounded-lg bg-accent text-primary">
          <Layers3 className="size-5" />
        </div>

        <span className="sr-only text-sm font-semibold sm:not-sr-only">
          Document Assistant
        </span>

        <span className="hidden text-muted-foreground md:inline">
          /
        </span>

        <span className="hidden text-sm text-muted-foreground md:inline">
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
                    className={`rounded-md px-3 py-2 text-xs whitespace-nowrap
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