export default function Loading() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-[#08090D]">
      <div className="flex flex-col items-center gap-4">
        <div className="relative">
          <div className="h-12 w-12 rounded-full border-2 border-[#252A3A]" />
          <div className="absolute inset-0 h-12 w-12 rounded-full border-2 border-t-[#8B5CF6] border-r-transparent border-b-transparent border-l-transparent animate-spin" />
        </div>
        <p className="text-sm text-[#94A3B8] animate-pulse">Loading SONIQ AI…</p>
      </div>
    </div>
  );
}
