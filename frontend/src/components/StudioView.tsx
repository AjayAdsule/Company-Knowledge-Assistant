import { Icon, type IconName } from './Icons'

const studioTools: Array<{ icon: IconName; title: string; description: string }> = [
  { icon: 'headphones', title: 'Audio overview', description: 'Turn documents into a spoken briefing' },
  { icon: 'presentation', title: 'Slide deck', description: 'Draft structured presentation outlines' },
  { icon: 'video', title: 'Video overview', description: 'Generate visual walkthrough scripts' },
  { icon: 'network', title: 'Mind map', description: 'Explore concepts and relationships' },
  { icon: 'fileText', title: 'Reports', description: 'Compile concise executive summaries' },
  { icon: 'cards', title: 'Flashcards', description: 'Create quick-review Q&A cards' },
  { icon: 'help', title: 'Quiz', description: 'Test understanding with sourced questions' },
  { icon: 'chart', title: 'Infographic', description: 'Highlight key metrics and timelines' },
]

export function StudioView({ onBackToChat }: { onBackToChat: () => void }) {
  return (
    <section className="studio-page" aria-label="Studio">
      <div className="studio-container">
        <div className="studio-head">
          <div>
            <p className="eyebrow">Coming soon</p>
            <h1>Studio</h1>
            <p className="studio-subtitle">
              Transform your notebook sources into briefings, study guides, and visual summaries.
              These actions will unlock once backend generation routes are added.
            </p>
          </div>
          <button type="button" className="btn-secondary" onClick={onBackToChat}>
            <Icon name="arrowLeft" size={16} />
            Back to chat
          </button>
        </div>

        <div className="studio-cards">
          {studioTools.map((tool) => (
            <button
              key={tool.title}
              type="button"
              className="studio-card"
              disabled
              title="Coming soon"
            >
              <span className="studio-card-icon">
                <Icon name={tool.icon} size={19} />
              </span>
              <span className="studio-card-copy">
                <strong>{tool.title}</strong>
                <span>{tool.description}</span>
              </span>
              <span className="soon-tag">Soon</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
