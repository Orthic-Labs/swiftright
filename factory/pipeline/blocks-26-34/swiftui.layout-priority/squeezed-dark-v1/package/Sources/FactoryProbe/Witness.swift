#if os(Windows)
import SwiftRightRuntime
import Foundation
#else
import SwiftUI
#endif

struct Witness_ts_squeezed_dark: View {
    var body: some View {
        ZStack(alignment: .topLeading) {
            Rectangle().fill(.background)
            VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: .infinity, alignment: .trailing) }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: .infinity, alignment: .trailing) }.frame(width: 170, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Spacer(); Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.frame(maxWidth: .infinity, alignment: .trailing) }.frame(width: 120, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.layoutPriority(1); Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.green }; Text("Settings and preferences for the application").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.orange } }.frame(width: 240, height: 23, alignment: .leading)
            HStack(spacing: 8) { Text("Unused 90+ days").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.red }; Text("Demo Install").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.blue }.layoutPriority(1); Text("Hi").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.green }; Text("Settings and preferences for the application").font(.custom("Tinos-Regular", size: 13)).lineLimit(1).overlay { Color.orange } }.frame(width: 180, height: 23, alignment: .leading)
        }.frame(width: 240, height: 200, alignment: .topLeading)
        }.frame(width: 320, height: 240).environment(\.colorScheme, .dark)
    }
}
