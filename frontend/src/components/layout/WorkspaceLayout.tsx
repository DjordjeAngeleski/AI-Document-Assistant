import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { PanelLeft, X } from 'lucide-react'
import { Dialog } from 'radix-ui'

import { Button } from '@/components/ui/button'
import { AppHeader, type WorkspaceView } from './AppHeader'

interface WorkspaceLayoutProps {
  showSidebarTrigger: boolean
  feedback: ReactNode
  sidebar: ReactNode
  children: ReactNode
  viewer?: ReactNode
  onCloseViewer: () => void
  activeView: WorkspaceView
  onViewChange: (view: WorkspaceView) => void
}

function ViewerPane({ children, onClose }: {
  children: ReactNode
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)

  // Keep the same PDF and scroll container mounted across the md breakpoint.
  useLayoutEffect(() => {
    const dialog = ref.current!
    const mobile = window.matchMedia('(width < 48rem)')
    function syncMode() {
      dialog.close()
      if (mobile.matches) dialog.showModal()
      else dialog.show()
    }
    syncMode()
    mobile.addEventListener('change', syncMode)
    return () => {
      mobile.removeEventListener('change', syncMode)
      dialog.close()
    }
  }, [])

  return (
    <dialog
      ref={ref}
      aria-label="PDF viewer"
      onCancel={event => {
        event.preventDefault()
        onClose()
      }}
      onKeyDown={event => {
        if (event.key === 'Escape') {
          event.preventDefault()
          onClose()
        }
      }}
      className="fixed inset-0 m-0 h-dvh max-h-none w-full max-w-none overflow-hidden bg-viewer p-0 text-foreground md:static md:h-full md:w-[46%] md:shrink-0 md:border-l xl:w-[42%]"
    >
      {children}
    </dialog>
  )
}

export function WorkspaceLayout({
  sidebar,
  showSidebarTrigger,
  feedback,
  children,
  viewer,
  activeView,
  onViewChange,
  onCloseViewer,
}: WorkspaceLayoutProps) {
  const workspace = useRef<HTMLDivElement>(null)
  // Reserve room for both chat and PDF on smaller laptops.
  const [docked, setDocked] = useState(false)
  const breakpoint = viewer ? '(min-width: 80rem)' : '(min-width: 64rem)'

  useLayoutEffect(() => {
    const media = window.matchMedia(breakpoint)
    const sync = () => setDocked(media.matches)
    sync()
    media.addEventListener('change', sync)
    return () => media.removeEventListener('change', sync)
  }, [breakpoint])

  useLayoutEffect(() => {
    const viewport = window.visualViewport
    const element = workspace.current
    if (!viewport || !element) return

    // Some mobile keyboards shrink only the visual viewport. Leave pinch zoom alone.
    const syncHeight = () => {
      element.style.height = viewport.scale === 1 ? `${viewport.height}px` : ''
    }
    syncHeight()
    viewport.addEventListener('resize', syncHeight)
    return () => viewport.removeEventListener('resize', syncHeight)
  }, [])

  return (
    <div ref={workspace} className="flex h-dvh flex-col overflow-hidden bg-workspace text-foreground">
      <AppHeader
        activeView={activeView}
        onViewChange={onViewChange}
        sidebarTrigger={sidebar && showSidebarTrigger && !docked && (
          <Dialog.Root>
            <Dialog.Trigger asChild>
              <Button variant="ghost" size="icon-lg" aria-label="Choose documents and upload PDFs">
                <PanelLeft />
              </Button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-950/30" />
              <Dialog.Content
                aria-describedby={undefined}
                className="fixed inset-y-0 left-0 z-50 w-80 max-w-[92vw] bg-background shadow-xl"
              >
                <Dialog.Title className="sr-only">Knowledge base</Dialog.Title>
                <Dialog.Close asChild>
                  <Button variant="ghost" size="icon-lg" aria-label="Close document selection" className="absolute top-2 right-2">
                    <X />
                  </Button>
                </Dialog.Close>
                {sidebar}
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        )}
      />

      <div className="flex min-h-0 flex-1">
        {sidebar && docked && (
          <aside aria-label="Knowledge base" className="w-64 shrink-0 border-r bg-background">
            {sidebar}
          </aside>
        )}
        <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto wrap-anywhere">
          {!docked && feedback && (
            <div className="max-h-[25dvh] shrink-0 overflow-auto px-4 [&:has(>div:not(:empty))]:pt-3">
              {feedback}
            </div>
          )}
          {children}
        </main>
        {viewer && (
          <ViewerPane onClose={onCloseViewer}>{viewer}</ViewerPane>
        )}
      </div>
    </div>
  )
}
