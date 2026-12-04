import { motion } from "framer-motion";

type LogoProps = {
  size?: number;
  className?: string;
  showWordmark?: boolean;
};

export function Logo({ size = 28, className = "", showWordmark = true }: LogoProps) {
  return (
    <motion.div
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      className={`inline-flex items-center gap-2.5 cursor-pointer select-none ${className}`}
    >
      <div
        className="flex items-center justify-center rounded-lg bg-[#1a1a1a] shadow-sm relative overflow-hidden"
        style={{ width: size, height: size }}
      >
        <div className="absolute inset-0 bg-gradient-to-br from-[#d4af37]/20 to-transparent pointer-events-none" />
        <svg
          width={size * 0.55}
          height={size * 0.55}
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <rect
            x="2"
            y="2"
            width="20"
            height="20"
            rx="4"
            stroke="#d4af37"
            strokeWidth="2.5"
          />
          <path
            d="M8 12L16 8V16L8 12Z"
            fill="#d4af37"
          />
        </svg>
      </div>
      {showWordmark && (
        <span
          className="font-bold tracking-tight text-[#1a1a1a]"
          style={{ fontSize: size * 0.65 }}
        >
          Reelize
        </span>
      )}
    </motion.div>
  );
}
