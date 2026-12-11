import React from "react";

interface LogoProps {
  className?: string;
  showText?: boolean;
}

export default function Logo({ className = "", showText = true }: LogoProps) {
  return (
    <div className={`flex items-center gap-3 ${className}`}>
      {/* CUFE School Badge Image */}
      <div className="relative w-10 h-10 flex-shrink-0 flex items-center justify-center rounded-xl bg-white shadow-md overflow-hidden">
        <img
          src="/logo1.jpg"
          alt="中央财经大学校徽"
          className="w-full h-full object-contain p-0.5"
        />
      </div>

      {showText && (
        <div className="flex flex-col">
          <span className="font-sans font-bold text-sm tracking-tight leading-none">
           <span className="text-[#b51d1d]">红帆·</span>
            <span className="text-[#1564c3]">智学</span>
          </span>
          <span className="font-sans font-semibold text-[10px] text-slate-500 tracking-wider mt-1">
            党建智能问答系统
          </span>
        </div>
      )}
    </div>
  );
}
