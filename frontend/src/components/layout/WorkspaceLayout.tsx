import type { ReactNode } from 'react'
import { AppHeader } from './AppHeader'
import type { WorkspaceView } from './AppHeader'

interface WorkspaceLayoutProps {
  sidebar: ReactNode
  children: ReactNode
  viewer?: ReactNode
  activeView: WorkspaceView
  onViewChange: (view: WorkspaceView) => void
}

export function WorkspaceLayout({
  sidebar,
  children,
  viewer,
  activeView,
  onViewChange,
}: WorkspaceLayoutProps) {
  return (
    <div className="flex min-h-svh flex-col bg-workspace text-foreground lg:h-svh lg:overflow-hidden">
      <AppHeader
       activeView={activeView}
       onViewChange={onViewChange}
       />

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
            
            {sidebar && (
            <aside
                aria-label="Knowledge base"
                className="w-full shrink-0 border-b bg-background lg:w-64 lg:overflow-y-auto lg:border-r lg:border-b-0"
            >
                {sidebar}
            </aside>
            )}

        <main className="min-h-0 min-w-0 flex-1 overflow-y-auto">
          {children}
        </main>

        {viewer && (
          <section
            aria-label="PDF viewer"
            className="min-w-0 border-t bg-viewer lg:w-[42%] lg:overflow-y-auto lg:border-t-0 lg:border-l"
          >
            {viewer}
          </section>
        )}
      </div>
    </div>
  )
}