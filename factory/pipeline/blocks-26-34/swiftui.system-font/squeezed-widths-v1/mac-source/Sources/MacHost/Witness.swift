#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_widths: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 0) { Text("All").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Updates").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Unused 90+ days").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Last thirty days").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Accounts and appearance").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("1,234.5 GB of 2,000 GB").font(.system(size: 13, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Storage monitor").font(.system(size: 13, weight: .semibold)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 0) { Text("Updated a few minutes ago").font(.system(size: 11, weight: .regular)).fixedSize().overlay { Color.red } }.frame(width: 240, height: 23, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
    }
}
