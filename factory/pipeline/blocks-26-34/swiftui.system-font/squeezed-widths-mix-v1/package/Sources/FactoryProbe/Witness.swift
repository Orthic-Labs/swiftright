#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_widths_mix: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 13, weight: .medium)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 13, weight: .semibold)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 13, weight: .bold)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("0123456789012345").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("STORAGE AND MONITOR").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("iiiiiiiiiiiiiiiiiiii").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("mmmmmmmmmmmm").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("a b c d e f g h i j").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
    }
}
