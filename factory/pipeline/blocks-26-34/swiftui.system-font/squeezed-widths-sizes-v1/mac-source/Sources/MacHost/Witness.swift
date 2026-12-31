#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_widths_sizes: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 10, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 11, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 12, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 15, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 17, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
    }
}
