type SectionHeadingProps = {
  eyebrow?: string;
  title: string;
  copy?: string;
  sideSlot?: React.ReactNode;
};

export function SectionHeading({
  eyebrow,
  title,
  copy,
  sideSlot,
}: SectionHeadingProps) {
  return (
    <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
      <div className="flex flex-col gap-1">
        {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
        <h2 className="text-xl font-semibold tracking-tight text-[var(--foreground)] md:text-[1.35rem]">
          {title}
        </h2>
        {copy ? (
          <p className="max-w-2xl text-sm text-[var(--muted-foreground)]">
            {copy}
          </p>
        ) : null}
      </div>
      {sideSlot ? <div>{sideSlot}</div> : null}
    </div>
  );
}
