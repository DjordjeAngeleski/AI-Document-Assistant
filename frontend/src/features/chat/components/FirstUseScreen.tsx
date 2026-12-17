import { Sparkles, FileText, Info } from 'lucide-react'
import type { ReactNode } from 'react'

interface FirstUseScreenProps {
  uploadZone: ReactNode
}


const workflow = [
  {
    title: 'Upload',
    description: 'Add PDFs and wait until they are ready.',
  },
  {
    title: 'Ask',
    description: 'Choose your sources and ask a question.',
  },
  {
    title: 'Verify',
    description: 'Select a cited page to inspect the evidence.',
  },
]

export function FirstUseScreen({
  uploadZone,
}: FirstUseScreenProps) {
  return (
    <div className="flex min-h-full shrink-0 items-center justify-center px-4 py-7 sm:px-8 sm:py-10 xl:px-10">
      <div className="grid w-full max-w-xl items-center gap-8 md:max-w-5xl md:grid-cols-[1.2fr_1fr] xl:gap-12">
        <section className="space-y-6">
          <div className="space-y-3">
            <span className="text-xs font-semibold uppercase tracking-widest text-primary">
              Get started
            </span>

            <h1 className="text-4xl font-semibold leading-tight tracking-tight xl:text-5xl">
              Ask your PDFs.
              <br />
              Check the source.
            </h1>

            <p className="max-w-md text-sm leading-relaxed text-muted-foreground">
              Upload a document, ask a question in plain language,
              and verify the answer on the original page.
            </p>
          </div>

          {uploadZone}

          <div className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
            <Info className="mt-0.5 size-4 shrink-0" />

            <p>
              Your PDFs become searchable after indexing.
              You will see them in your knowledge base.
            </p>
          </div>
        </section>

        <section className="space-y-3">
          <div className="space-y-3 rounded-xl border bg-viewer p-4">
            <div className="flex items-center gap-2 text-xs font-semibold tracking-wide text-primary">
              <LayersLabel />
              HOW ANSWERS ARE VERIFIED
            </div>

            <div className="space-y-2 rounded-lg border bg-background p-4">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Sparkles className="size-3 text-primary" />
                Example answer and citation
              </div>

              <p className="text-sm font-medium">
                The nightly hotel cap is EUR 85.
              </p>

              <div className="flex items-center gap-2 text-xs">
                <FileText className="size-3 text-muted-foreground" />
                <span className="text-muted-foreground">
                  Travel Policy.pdf
                </span>
                <span className="font-medium text-muted-foreground">
                  · Page 2
                </span>
              </div>
            </div>

            <div className="space-y-3 rounded-lg border bg-white p-4 text-slate-900">
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Original PDF / Page 2
              </p>

              <h3 className="font-serif text-lg">
                2. Accommodation
              </h3>

              <p className="border-l-2 border-evidence bg-evidence-muted p-2 font-serif text-sm leading-relaxed">
                The maximum hotel reimbursement for employees
                is EUR 85 per night.
              </p>
            </div>
          </div>

          <div className="space-y-4 rounded-xl border bg-background p-4">
            {workflow.map((step, index) => (
              <div key={step.title} className="flex items-start gap-3">
                <span className="rounded-md bg-accent px-2 py-1 text-xs font-medium text-primary">
                  {String(index + 1).padStart(2, '0')}
                </span>

                <div className="space-y-0.5">
                  <p className="text-xs font-semibold">
                    {step.title}
                  </p>

                  <p className="text-xs text-muted-foreground">
                    {step.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  )
}

function LayersLabel() {
  return <Sparkles className="size-4" aria-hidden="true" />
}