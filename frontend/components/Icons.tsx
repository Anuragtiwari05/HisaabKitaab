// Icons.tsx
// Job of this file: every small picture (icon) the app uses.
// They come from the lucide-react icon set. We keep the short names the rest
// of the code already uses (ChatIcon, BookIcon...), so changing an icon only
// needs a change here. The WhatsApp logo is not part of lucide (it is a brand
// mark), so it is drawn by hand.
// Icons are hidden from screen readers (aria-hidden), because the text next
// to them already says the same thing.

import {
  ArrowDown,
  ArrowUp,
  BarChart3,
  Bell,
  BookOpen,
  Camera,
  Check,
  ChevronDown,
  Clock,
  Copy,
  Download,
  Eye,
  EyeOff,
  Globe,
  ImageIcon as LucideImage,
  KeyRound,
  LogOut,
  MessageCircle,
  Mic,
  Minus,
  Ellipsis,
  Package,
  Pencil,
  Phone,
  Plus,
  Printer,
  QrCode,
  Receipt,
  Search,
  SearchX,
  Sparkles,
  Send,
  Settings,
  Share2,
  ShoppingBasket,
  ShoppingCart,
  Sprout,
  Square,
  Store,
  Table2,
  Trash2,
  Truck,
  Upload,
  Volume2,
  X,
  type LucideIcon,
  type LucideProps,
} from "lucide-react";
import type { SVGProps } from "react";

/** Wraps a lucide icon so it is hidden from screen readers and keeps our default size. */
function make(Glyph: LucideIcon) {
  return function WrappedIcon(props: LucideProps) {
    return <Glyph aria-hidden="true" size={24} strokeWidth={2} {...props} />;
  };
}

export const ChatIcon = make(MessageCircle);
export const BookIcon = make(BookOpen);
export const ChartIcon = make(BarChart3);
export const BellIcon = make(Bell);
export const SendIcon = make(Send);
export const SearchIcon = make(Search);
export const NoResultsIcon = make(SearchX);
export const CheckIcon = make(Check);
export const CloseIcon = make(X);
export const PhoneIcon = make(Phone);
export const MicIcon = make(Mic);
export const StopIcon = make(Square);
export const VolumeIcon = make(Volume2);
export const PrinterIcon = make(Printer);
export const GlobeIcon = make(Globe);
export const TableIcon = make(Table2);
export const ChevronDownIcon = make(ChevronDown);
export const ReceiptIcon = make(Receipt);
export const CartIcon = make(ShoppingCart);
export const BasketIcon = make(ShoppingBasket);
export const PlusIcon = make(Plus);
export const MinusIcon = make(Minus);
export const MoreIcon = make(Ellipsis);
export const TrashIcon = make(Trash2);
export const BoxIcon = make(Package);
export const ArrowUpIcon = make(ArrowUp);
export const ArrowDownIcon = make(ArrowDown);
export const LogoutIcon = make(LogOut);
export const StoreIcon = make(Store);
export const PencilIcon = make(Pencil);
export const ImageIcon = make(LucideImage);
export const UploadIcon = make(Upload);
export const CameraIcon = make(Camera);
export const ClockIcon = make(Clock);
export const TruckIcon = make(Truck);
export const SproutIcon = make(Sprout);
export const SparklesIcon = make(Sparkles);
export const ShareIcon = make(Share2);
export const SettingsIcon = make(Settings);
export const QrIcon = make(QrCode);
export const CopyIcon = make(Copy);
export const DownloadIcon = make(Download);
export const KeyIcon = make(KeyRound);
export const EyeIcon = make(Eye);
export const EyeOffIcon = make(EyeOff);

/** The WhatsApp logo (drawn by hand, because lucide has no brand logos). */
export function WhatsAppIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      <path d="M3 21l1.6-4.7A9 9 0 1 1 8 19.6L3 21Z" />
      <path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1.3-1.5-2-1-1 .7a4 4 0 0 1-1.7-1.7l.7-1-1-2L9 9.5Z" />
    </svg>
  );
}
